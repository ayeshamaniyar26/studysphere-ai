import ipaddress
import re
import socket
from urllib.parse import parse_qs, urljoin, urlsplit

import certifi
import requests
import urllib3
from bs4 import BeautifulSoup
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import YouTubeTranscriptApiException

from .text_processing import StudyError


def parse_url(url):
    try:
        parts = urlsplit(url)
        if (
            not parts.hostname
            or parts.scheme not in ("https", "http")
            or parts.username is not None
            or parts.port not in (None, 80, 443)
            or "\\" in url
            or any(c.isspace() for c in url)
        ):
            raise ValueError
    except ValueError as exc:
        raise StudyError("Enter a public http or https address.") from exc
    return parts


def youtube_id(url):
    parts = parse_url(url)
    host = parts.hostname
    if host in ("youtu.be", "www.youtu.be"):
        video = parts.path[1:].split("/")[0]
    elif host in (
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
    ):
        video = (
            parse_qs(parts.query).get("v", [""])[0]
            if parts.path == "/watch"
            else parts.path.split("/")[-1]
            if parts.path.startswith(("/embed/", "/shorts/", "/live/"))
            else ""
        )
    else:
        return None
    if not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
        raise StudyError("Use a YouTube video link, not a channel or playlist.")
    return video


class TimedSession(requests.Session):
    def request(self, *args, **kwargs):
        kwargs["timeout"] = (5, 15)
        return super().request(*args, **kwargs)


def transcript(video, language="en"):
    try:
        with TimedSession() as client:
            tracks = list(YouTubeTranscriptApi(http_client=client).list(video))
            if not tracks:
                raise StudyError("This video has no available captions.")
            track = next((t for t in tracks if t.language_code == language), tracks[0])
            text = " ".join(s.text for s in track.fetch()).strip()
            if not text:
                raise StudyError("This transcript is empty.")
            return track.language, text
    except (YouTubeTranscriptApiException, requests.RequestException, KeyError) as exc:
        raise StudyError(
            "YouTube could not provide captions. Check access or upload a transcript as TXT."
        ) from exc


def public_ip(host, port):
    addresses = [
        r[4][0] for r in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ]
    if not addresses or any(
        not ipaddress.ip_address(a).is_global or ipaddress.ip_address(a).is_multicast
        for a in addresses
    ):
        raise StudyError("Only public websites are supported.")
    return addresses[0]


def website(url):
    try:
        for _ in range(4):
            parts = parse_url(url)
            host = parts.hostname.encode("idna").decode()
            secure = parts.scheme == "https"
            port = parts.port or (443 if secure else 80)
            ip = public_ip(host, port)
            # Connect to the validated address, retaining the original TLS hostname.
            pool = (
                urllib3.HTTPSConnectionPool(
                    ip,
                    port,
                    server_hostname=host,
                    assert_hostname=host,
                    cert_reqs="CERT_REQUIRED",
                    ca_certs=certifi.where(),
                )
                if secure
                else urllib3.HTTPConnectionPool(ip, port)
            )
            with pool:
                path = parts.path or "/"
                if parts.query:
                    path += "?" + parts.query
                with pool.urlopen(
                    "GET",
                    path,
                    headers={
                        "Host": host,
                        "User-Agent": "StudySphere/1.0",
                        "Accept-Encoding": "identity",
                    },
                    redirect=False,
                    retries=False,
                    timeout=urllib3.Timeout(connect=5, read=10),
                    preload_content=False,
                ) as r:
                    if r.status in (301, 302, 303, 307, 308) and r.headers.get(
                        "Location"
                    ):
                        url = urljoin(url, r.headers["Location"])
                        continue
                    if r.status != 200:
                        raise StudyError(
                            f"Website returned HTTP {r.status}. Try a public article."
                        )
                    if r.headers.get("Content-Type", "").split(";")[0].strip() not in (
                        "text/html",
                        "text/plain",
                        "application/xhtml+xml",
                    ):
                        raise StudyError("Please choose an HTML page or plain text.")
                    data = r.read(2000001, decode_content=False)
                    if len(data) > 2000000:
                        raise StudyError("Page exceeds the 2 MB limit.")
                    soup = BeautifulSoup(data, "html.parser")
                    for node in soup.select("script,style,nav,footer,noscript,aside"):
                        node.decompose()
                    text = (soup.find("article") or soup.find("main") or soup).get_text(
                        " ", strip=True
                    )
                    if not text:
                        raise StudyError("No readable text was found on this page.")
                    return text
        raise StudyError("Too many redirects.")
    except (OSError, urllib3.exceptions.HTTPError, UnicodeError) as exc:
        raise StudyError(
            "Could not reach the website. Check the URL or try again later."
        ) from exc
