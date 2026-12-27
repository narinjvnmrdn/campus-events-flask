"""robots.txt and sitemap.xml so search engines can index the public pages."""
from flask import Blueprint, Response, render_template, url_for

from ..services import event_service

bp = Blueprint("seo", __name__)


@bp.get("/robots.txt")
def robots():
    lines = ["User-agent: *", "Allow: /", f"Sitemap: {url_for('seo.sitemap', _external=True)}"]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    urls = [url_for("events.index", _external=True)]
    urls += [
        url_for("events.detail", event_id=event.id, _external=True)
        for event, _ in event_service.list_upcoming()
    ]
    return Response(render_template("sitemap.xml", urls=urls), mimetype="application/xml")
