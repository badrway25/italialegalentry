"""ILE-7.3 «fonti»: a source's own facts, and the legal review of an article (one additive migration)."""

from __future__ import annotations

import datetime as dt
import re

import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone
from freezegun import freeze_time

from audit.models import AuditEvent
from cms import forbidden
from cms.models import PublicationStatus
from news import services
from news.admin import ArticleAdmin, ArticleAdminForm
from news.editorial import clean_link_list, validate_link_list
from news.models import Article, LegalReview

pytestmark = pytest.mark.django_db

GOOD = {"label": "Source de test", "url": "https://example.org/a"}
TODAY = "2026-11-29"


# ---- 1. the validator and the normaliser ----------------------------------------------------------------------------


@freeze_time(f"{TODAY} 10:00:00")
def test_two_optional_keys_are_accepted_and_kept():
    item = dict(GOOD, published="2026-11-01", official=True)
    validate_link_list([item])
    assert clean_link_list([item]) == [
        {"label": "Source de test", "url": "https://example.org/a", "published": "2026-11-01", "official": True}
    ]
    assert clean_link_list([dict(GOOD, published=f" {TODAY} ")])[0]["published"] == TODAY, "today is not the future"


def test_an_item_without_them_stays_as_it_was():
    assert clean_link_list([GOOD]) == [GOOD]
    assert clean_link_list([dict(GOOD, official=False)]) == [GOOD], "false says nothing: the key is omitted"
    assert clean_link_list([]) == [] and clean_link_list(None) == []


@freeze_time(f"{TODAY} 10:00:00")
@pytest.mark.parametrize(
    "extra",
    [
        {"published": "2026-02-30"},  # impossible day
        {"published": "01/11/2026"},  # not ISO
        {"published": "2026-13-01"},
        {"published": "2026-11-30"},  # tomorrow
        {"published": 20261101},  # not a string
        {"published": ""},
        {"official": "true"},  # not a JSON boolean
        {"official": 1},
        {"colour": "red"},  # unknown key, still refused
    ],
)
def test_refused(extra):
    with pytest.raises(ValidationError) as exc:
        validate_link_list([dict(GOOD, **extra)])
    assert "Lien n°1" in exc.value.messages[0]


def test_the_existing_refusals_are_unchanged():
    for bad in ("x", [1], [{"label": "", "url": "https://example.org/"}], [{"label": "a", "url": "ftp://x.org/"}]):
        with pytest.raises(ValidationError):
            validate_link_list(bad)


# ---- 2. the migration -----------------------------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_the_migration_is_additive_and_reversible():
    executor = MigrationExecutor(connection)
    try:
        executor.migrate([("news", "0001_initial")])
        old = MigrationExecutor(connection).loader.project_state([("news", "0001_initial")]).apps
        Cat, Art = old.get_model("news", "NewsCategory"), old.get_model("news", "Article")
        cat = Cat.objects.create(slug="cat-mig", name_fr="Cat")
        links = [{"label": "Source de test", "url": "https://example.org/x"}]
        row = Art.objects.create(
            slug="mig",
            category=cat,
            title_fr="Titre",
            summary_fr="Résumé",
            body_fr="Corps.",
            status="published",
            published_at=timezone.now(),
            source_links=links,
        )
        executor = MigrationExecutor(connection)
        executor.migrate([("news", "0002_legal_review_and_sources")])
        article = Article.objects.get(pk=row.pk)
        assert article.legal_review == "pending" and article.legal_reviewed_at is None
        assert article.legal_reviewer is None
        # ILE-7.4 — a rollback of the CODE alone must leave a working site: the previous release's model does not know
        # the three columns, and a row it writes on the new schema still gets «pending» (the database's own default)
        written_by_the_previous_release = Art.objects.create(
            slug="mig-old-code",
            category=cat,
            title_fr="Titre écrit par la version précédente",
            summary_fr="Résumé",
            body_fr="Corps.",
            status="draft",
        )
        fresh = Article.objects.get(pk=written_by_the_previous_release.pk)
        assert fresh.legal_review == "pending" and fresh.legal_reviewed_at is None and fresh.legal_reviewer is None
        assert article.source_links == links and article.status == "published", "nothing rewritten"
        assert article.is_live()
        executor = MigrationExecutor(connection)
        executor.migrate([("news", "0001_initial")])
        columns = {c.name for c in connection.introspection.get_table_description(connection.cursor(), "news_article")}
        assert not columns & {"legal_review", "legal_reviewed_at", "legal_reviewer_id"}
        executor = MigrationExecutor(connection)
        executor.migrate([("news", "0002_legal_review_and_sources")])
    finally:
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        Article.objects.filter(slug__in=["mig", "mig-old-code"]).delete()


def test_a_public_article_is_still_served_with_the_review_pending(article_factory, client_fr):
    article = article_factory("Déjà en ligne", slug="deja")
    assert article.legal_review == LegalReview.PENDING and article.is_live()
    assert client_fr.get(article.get_absolute_url()).status_code == 200


# ---- 3. the rule ----------------------------------------------------------------------------------------------------


def test_publish_is_refused_while_pending_and_writes_nothing(article_factory, publisher_user):
    article = article_factory("P", slug="p", status=PublicationStatus.REVIEW)
    with pytest.raises(services.WorkflowError) as exc:
        services.publish(article, publisher_user)
    assert "revue juridique est en attente" in exc.value.messages[0]
    article.refresh_from_db()
    assert article.status == PublicationStatus.REVIEW and article.published_at is None
    assert article.reviewer is None and article.last_reviewed_at is None
    assert not AuditEvent.objects.filter(action="news.article.published").exists()


@pytest.mark.parametrize("settle", ["mark_legally_reviewed", "mark_legal_review_not_required"])
def test_publish_is_allowed_once_the_review_is_settled(article_factory, publisher_user, settle):
    article = article_factory("S", slug="s", status=PublicationStatus.REVIEW)
    getattr(services, settle)(article, publisher_user)
    services.publish(article, publisher_user)
    assert article.status == PublicationStatus.PUBLISHED
    # who PUBLISHED keeps its own meaning, apart from who reviewed the law
    assert article.reviewer == publisher_user and article.legal_reviewer == publisher_user


def test_clean_refuses_the_entry_only(article_factory):
    draft = article_factory("D", slug="d", status=PublicationStatus.DRAFT)
    draft.full_clean()
    draft.status = PublicationStatus.PUBLISHED
    with pytest.raises(ValidationError) as exc:
        draft.full_clean()
    assert "status" in exc.value.message_dict
    draft.status = PublicationStatus.SCHEDULED
    draft.publish_at = timezone.now() + dt.timedelta(days=2)
    with pytest.raises(ValidationError):
        draft.full_clean()
    draft.legal_review = LegalReview.NOT_REQUIRED
    draft.full_clean()
    new = Article(slug="n", title_fr="N", summary_fr="N", body_fr="N", status=PublicationStatus.PUBLISHED)
    new.category_id = draft.category_id
    with pytest.raises(ValidationError):
        new.full_clean()
    # already public when the rule lands: stays public and editable (not retroactive)
    live = article_factory("L", slug="l")
    assert live.legal_review == LegalReview.PENDING
    live.title_fr = "L modifié"
    live.full_clean()
    live.save()


def test_the_three_services_stamp_and_audit(article_factory, publisher_user, staff_user):
    article = article_factory("T", slug="t", status=PublicationStatus.REVIEW)
    for service in (
        services.mark_legally_reviewed,
        services.mark_legal_review_not_required,
        services.reopen_legal_review,
    ):
        with pytest.raises(PermissionDenied):
            service(article, staff_user)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.PENDING

    services.mark_legally_reviewed(article, publisher_user)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.REVIEWED and article.is_legally_cleared
    assert article.legal_reviewer == publisher_user and article.legal_reviewed_at is not None

    services.mark_legal_review_not_required(article, publisher_user)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.NOT_REQUIRED and article.legal_reviewer == publisher_user

    services.reopen_legal_review(article, publisher_user)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.PENDING and not article.is_legally_cleared
    assert article.legal_reviewer is None and article.legal_reviewed_at is None

    actions = set(AuditEvent.objects.filter(target_type="Article").values_list("action", flat=True))
    assert {
        "news.article.legal_review.reviewed",
        "news.article.legal_review.not_required",
        "news.article.legal_review.reopened",
    } <= actions


# ---- 4. the admin ---------------------------------------------------------------------------------------------------


def _request(rf, user):
    request = rf.post("/backoffice/news/article/")
    request.user = user
    request.session = {}
    request._messages = FallbackStorage(request)
    return request


def test_admin_columns_filter_fieldset_and_readonly(rf, publisher_user, article_factory):
    model_admin = ArticleAdmin(Article, AdminSite())
    assert "legal_review_badge" in model_admin.list_display and "legal_review" in model_admin.list_filter
    article = article_factory("A", slug="a", status=PublicationStatus.DRAFT)
    request = _request(rf, publisher_user)
    assert {"legal_review", "legal_reviewed_at", "legal_reviewer"} <= set(
        model_admin.get_readonly_fields(request, article)
    )
    fieldsets = {str(name): opts["fields"] for name, opts in model_admin.get_fieldsets(request, article)}
    assert fieldsets["Revue juridique"] == ("legal_review", "legal_reviewed_at", "legal_reviewer")
    assert "revue juridique en attente" in str(model_admin.legal_review_badge(article)).lower()
    actions = model_admin.get_actions(request)
    assert {"action_legal_reviewed", "action_legal_not_required", "action_legal_reopen"} <= set(actions)


def test_the_actions_need_the_publish_permission(rf, staff_user, publisher_user):
    model_admin = ArticleAdmin(Article, AdminSite())
    staff_actions = model_admin.get_actions(_request(rf, staff_user))
    assert not {"action_legal_reviewed", "action_legal_not_required", "action_legal_reopen"} & set(staff_actions)


def test_the_actions_run(rf, publisher_user, article_factory):
    article = article_factory("A", slug="act", status=PublicationStatus.REVIEW)
    model_admin = ArticleAdmin(Article, AdminSite())
    request = _request(rf, publisher_user)
    qs = Article.objects.filter(pk=article.pk)
    model_admin.action_legal_reviewed(request, qs)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.REVIEWED
    model_admin.action_legal_reopen(request, qs)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.PENDING
    model_admin.action_legal_not_required(request, qs)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.NOT_REQUIRED


class _Form:
    def __init__(self, changed):
        self.changed_data = changed


@pytest.mark.parametrize("field", ["title_fr", "summary_fr", "body_fr", "source_links"])
def test_a_changed_text_reopens_a_reviewed_article(rf, publisher_user, article_factory, field):
    article = article_factory("R", slug="r")
    services.mark_legally_reviewed(article, publisher_user)
    model_admin = ArticleAdmin(Article, AdminSite())
    request = _request(rf, publisher_user)
    model_admin.save_model(request, article, _Form([field]), True)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.PENDING
    assert article.legal_reviewer is None and article.legal_reviewed_at is None
    assert article.status == PublicationStatus.PUBLISHED, "a live article is not unpublished"
    assert any("revue juridique est à refaire" in str(m) for m in request._messages)
    assert AuditEvent.objects.filter(action="news.article.legal_review.reopened").exists()


def test_a_changed_caption_does_not_reopen(rf, publisher_user, article_factory):
    article = article_factory("C", slug="c")
    services.mark_legally_reviewed(article, publisher_user)
    model_admin = ArticleAdmin(Article, AdminSite())
    request = _request(rf, publisher_user)
    article.image_caption = "Légende"
    model_admin.save_model(request, article, _Form(["image_caption"]), True)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.REVIEWED and article.legal_reviewer == publisher_user
    assert not list(request._messages)


def test_not_required_is_not_reset_by_a_text_change(rf, publisher_user, article_factory):
    article = article_factory("N", slug="nr")
    services.mark_legal_review_not_required(article, publisher_user)
    ArticleAdmin(Article, AdminSite()).save_model(_request(rf, publisher_user), article, _Form(["body_fr"]), True)
    article.refresh_from_db()
    assert article.legal_review == LegalReview.NOT_REQUIRED


def test_the_admin_form_keeps_the_two_keys():
    form = ArticleAdminForm()
    form.cleaned_data = {"source_links": [dict(GOOD, official=True)]}
    assert form.clean_source_links() == [dict(GOOD, official=True)]


# ---- 5. the public page ---------------------------------------------------------------------------------------------

PLAIN_LI = (
    '<li><a href="https://example.org/a" rel="noopener noreferrer external">Source de test</a>'
    ' <span class="autorita__host">example.org</span></li>'
)


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_a_plain_source_renders_as_before(client, article_factory, lang):
    article = article_factory("Plain", slug="plain", source_links=[GOOD])
    with_lang = client.get(_url_in(article, lang))
    assert with_lang.status_code == 200
    html = with_lang.content.decode()
    assert PLAIN_LI in html
    assert "fonti__nota" not in html and "<time" in html  # the dates, not a source note
    assert "Revue juridique" not in html and "Revisione giuridica" not in html and "fonti__nota" not in html


def _url_in(article, lang):
    from django.utils import translation

    with translation.override(lang):
        return article.get_absolute_url()


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
@freeze_time(f"{TODAY} 10:00:00")
def test_an_official_dated_source_shows_its_tag_and_time(client, article_factory, lang):
    link = dict(GOOD, official=True, published="2026-10-05")
    article = article_factory("Official", slug="official", source_links=[link])
    html = client.get(_url_in(article, lang)).content.decode()
    assert html.count('class="fonti__nota"') == 2
    assert '<time datetime="2026-10-05">05.10.2026</time>' in html
    expected = {"fr": "Source officielle", "it": "Fonte ufficiale", "en": "Official source", "ar": "مصدر رسمي"}
    assert expected[lang] in html
    assert PLAIN_LI.rsplit("</li>", 1)[0] in html, "the name and the host are as today"


def test_a_source_dated_only_or_official_only(client, article_factory):
    article = article_factory(
        "Mixed",
        slug="mixed",
        source_links=[dict(GOOD, official=True), dict(GOOD, label="Autre", published="2026-09-01")],
    )
    html = client.get(_url_in(article, "it")).content.decode()
    assert html.count("Fonte ufficiale") == 1 and html.count("pubblicata il") == 1


@pytest.mark.parametrize("lang", ["fr", "it", "en", "ar"])
def test_the_review_line_only_when_reviewed(client, article_factory, publisher_user, lang):
    article = article_factory("Rev", slug="rev")
    url = _url_in(article, lang)
    markers = (
        "Revue juridique effectuée",
        "Revisione giuridica effettuata",
        "Legal review completed",
        "المراجعة القانونية",
    )
    assert not any(m in client.get(url).content.decode() for m in markers), "pending: nothing"
    services.mark_legal_review_not_required(article, publisher_user)
    assert not any(m in client.get(url).content.decode() for m in markers), "not required: nothing"
    with freeze_time("2026-11-20 09:00:00"):
        services.mark_legally_reviewed(article, publisher_user)
    html = client.get(url).content.decode()
    assert '<time datetime="2026-11-20">20.11.2026</time>' in html
    assert sum(m in html for m in markers) >= 1
    assert publisher_user.email not in html
    full_name = getattr(publisher_user, "full_name", "") or ""
    assert not full_name or full_name not in html, "the reviewer's name is never public"


def test_the_italian_review_line_character_for_character(client, article_factory, publisher_user):
    article = article_factory("It", slug="it-line")
    with freeze_time("2026-11-20 09:00:00"):
        services.mark_legally_reviewed(article, publisher_user)
    html = client.get(_url_in(article, "it")).content.decode()
    assert "Revisione giuridica effettuata il <time" in html


def test_no_forbidden_formulation_on_the_page(client, article_factory, publisher_user):
    article = article_factory("Scan", slug="scan", source_links=[dict(GOOD, official=True, published="2026-10-05")])
    services.mark_legally_reviewed(article, publisher_user)
    for lang in ("fr", "it", "en", "ar"):
        html = client.get(_url_in(article, lang)).content.decode()
        text = html.split('<section class="article__sources"', 1)[1].split("</section>", 1)[0]
        head = html.split('<p class="notizia__fatti', 1)[1].split("</p>", 1)[0]
        assert forbidden.scan(re.sub(r"<[^>]+>", " ", text + head)) == []


def test_the_json_ld_is_left_as_it_is(client, article_factory, publisher_user):
    article = article_factory("Ld", slug="ld", source_links=[dict(GOOD, official=True)])
    services.mark_legally_reviewed(article, publisher_user)
    html = client.get(_url_in(article, "fr")).content.decode()
    ld = html.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
    assert "legal" not in ld.lower() and "official" not in ld.lower()
