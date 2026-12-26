"""Fetch and validate private remediation evidence inside one Overcut instance."""
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPORT_LIMIT = 1024 * 1024
IMAGE_LIMIT = 4 * 1024 * 1024
IMAGE_COUNT = 6
ATTACHMENT = re.compile(
    r"/user-attachments/assets/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
)
IMAGE_HOSTS = {"user-images.githubusercontent.com", "private-user-images.githubusercontent.com"}
GITHUB_ASSET_BUCKET = "github-production-user-asset-6210df.s3.amazonaws.com"
FORMATS = {"image/png": "png", "image/jpeg": "jpeg", "image/webp": "webp"}
INLINE_IMAGE = re.compile(r"!\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|([^\s)]+))")
REFERENCE_IMAGE = re.compile(r"!\[([^\]\n]+)\](?:\[([^\]\n]*)\])?(?!\()")
REFERENCE_LINK = re.compile(r"(?m)^ {0,3}\[([^\]\n]+)\]:\s*(?:<([^>\n]+)>|([^\s]+))")


class ImageMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.sources.extend(value for key, value in attrs if key == "src" and value)


def image_sources(markdown):
    # Keep the Markdown itself verbatim. Ignore common literal code spans for image discovery.
    markup = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[^\S\n]*(?:\n|$)", "", markdown)
    markup = re.sub(r"(`+)[^`\n]+\1", "", markup)
    labels = {" ".join(label.casefold().split()): angle or bare
              for label, angle, bare in REFERENCE_LINK.findall(markup)}
    sources = [angle or bare for angle, bare in INLINE_IMAGE.findall(markup)]
    for alt, label in REFERENCE_IMAGE.findall(markup):
        target = labels.get(" ".join((label or alt).casefold().split()))
        if target:
            sources.append(target)
    html = ImageMarkup()
    html.feed(markup)
    return list(dict.fromkeys(unescape(source) for source in [*sources, *html.sources]))


def attachment_url(url):
    if len(url) > 4096 or any(ord(char) <= 32 or ord(char) >= 127 for char in url):
        return False
    try:
        address = urlsplit(url)
    except ValueError:
        return False
    if address.scheme != "https" or address.fragment:
        return False
    if address.netloc == "github.com":
        return not address.query and ATTACHMENT.fullmatch(address.path) is not None
    return address.netloc in IMAGE_HOSTS and bool(address.path.lstrip("/"))


class AttachmentRedirect(HTTPRedirectHandler):
    max_redirections = 2
    max_repeats = 1

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        source = urlsplit(req.full_url)
        target = urlsplit(newurl)
        asset = ATTACHMENT.fullmatch(source.path) if source.netloc == "github.com" else None
        github_asset = (asset and target.scheme == "https" and target.netloc == GITHUB_ASSET_BUCKET
                        and not target.fragment and bool(target.query)
                        and re.fullmatch(rf"/[0-9]+/[0-9]+-{asset[1]}\.(?:png|jpe?g|webp)", target.path, re.I))
        if not attachment_url(newurl) and not github_asset:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def valid_image(data, extension):
    if extension == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == "jpeg":
        return data.startswith(b"\xff\xd8\xff")
    return extension == "webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP"


def download_attachment(url):
    # Deliberately omit GitHub API credentials, cookies and referrer.
    request = Request(url, headers={"Accept": "image/png,image/jpeg,image/webp"})
    with build_opener(AttachmentRedirect()).open(request, timeout=5) as response:
        extension = FORMATS.get(response.headers.get_content_type())
        if not extension:
            return None
        data = response.read(IMAGE_LIMIT + 1)
        if len(data) <= IMAGE_LIMIT and valid_image(data, extension):
            return extension, data
    return None


def write_report(markdown, task_path, download=download_attachment):
    if not isinstance(markdown, str):
        raise ValueError("Missing private report")
    report = markdown.encode("utf-8")
    if not report.strip() or len(report) > REPORT_LIMIT:
        raise ValueError("Invalid private report size")
    directory = task_path.with_name("advisory-report")
    directory.mkdir(mode=0o700)
    (directory / "report.md").write_bytes(report)
    sources = image_sources(markdown)
    entries = []
    for index, source in enumerate(sources[:IMAGE_COUNT], 1):
        # The source stays in report.md. Omit it from the file manifest and delivery status.
        result = None
        if attachment_url(source):
            try:
                result = download(source)
            except (OSError, HTTPError, ValueError):
                pass
        if not result:
            entries.append({"status": "unavailable"})
            continue
        extension, data = result
        name = f"image-{index}.{extension}"
        (directory / name).write_bytes(data)
        entries.append({"status": "available", "file": name, "sha256": sha256(data).hexdigest()})
    manifest = {"task": sha256(task_path.read_bytes()).hexdigest(),
                "report": sha256(report).hexdigest(),
                "images": entries, "additionalImages": max(0, len(sources) - IMAGE_COUNT)}
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def checked_bytes(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("Missing or invalid private evidence file")
    return path.read_bytes()


def check_report(task_path):
    directory = task_path.with_name("advisory-report")
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Missing private report directory")
    manifest = json.loads(checked_bytes(directory / "manifest.json", 8192))
    if set(manifest) != {"task", "report", "images", "additionalImages"}:
        raise ValueError("Invalid private report manifest")
    report = checked_bytes(directory / "report.md", REPORT_LIMIT)
    if (manifest["task"] != sha256(checked_bytes(task_path, 8192)).hexdigest()
            or manifest["report"] != sha256(report).hexdigest() or not report.strip()):
        raise ValueError("Changed private report")
    sources = image_sources(report.decode("utf-8"))
    if (len(manifest["images"]) != min(len(sources), IMAGE_COUNT)
            or manifest["additionalImages"] != max(0, len(sources) - IMAGE_COUNT)):
        raise ValueError("Incomplete private image manifest")
    for index, entry in enumerate(manifest["images"], 1):
        if entry == {"status": "unavailable"}:
            continue
        if set(entry) != {"status", "file", "sha256"} or entry["status"] != "available":
            raise ValueError("Invalid private image status")
        name = entry["file"]
        if not re.fullmatch(rf"image-{index}\.(?:png|jpeg|webp)", name):
            raise ValueError("Invalid private image filename")
        data = checked_bytes(directory / name, IMAGE_LIMIT)
        if not valid_image(data, name.rsplit(".", 1)[1]) or sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("Changed private image")

    return manifest
