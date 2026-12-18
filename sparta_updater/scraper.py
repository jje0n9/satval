"""SPARTA website scraping helpers for the SatVAL updater."""

import json
import logging
import math
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup, Tag

from .config import (
    CACHE_DIR,
    CACHE_TTL_DAYS,
    REQUEST_DELAY_SEC,
    SPARTA_BASE,
    SPARTA_TECHNIQUE_INDEX,
    USER_AGENT,
    VERSION_FILE,
)
from .models import RiskScores, SubTechnique, Tactic, Technique
from .source_history import technique_url

logger = logging.getLogger(__name__)

_TACTIC_NAME_MAP: dict[str, Tactic] = {
    "reconnaissance": Tactic.REC,
    "resource development": Tactic.RD,
    "resource-development": Tactic.RD,
    "initial access": Tactic.IA,
    "initial-access": Tactic.IA,
    "execution": Tactic.EX,
    "persistence": Tactic.PER,
    "defense evasion": Tactic.DE,
    "defense-evasion": Tactic.DE,
    "lateral movement": Tactic.LM,
    "lateral-movement": Tactic.LM,
    "exfiltration": Tactic.EXF,
    "impact": Tactic.IMP,
}

_ID_PREFIX_TO_TACTIC: dict[str, Tactic] = {
    "REC": Tactic.REC,
    "RD": Tactic.RD,
    "IA": Tactic.IA,
    "EX": Tactic.EX,
    "PER": Tactic.PER,
    "DE": Tactic.DE,
    "LM": Tactic.LM,
    "EXF": Tactic.EXF,
    "IMP": Tactic.IMP,
}


def _tactic_from_id(technique_id: str) -> Tactic:
    """Infer the tactic enum from a SPARTA technique id."""
    prefix = technique_id.split("-")[0]
    return _ID_PREFIX_TO_TACTIC.get(prefix, Tactic.EX)


def _tactic_from_name(name: str) -> Optional[Tactic]:
    """Map a SPARTA tactic name to a Tactic enum."""
    return _TACTIC_NAME_MAP.get(name.lower().strip())


class SpartaScraper:
    """Fetch SPARTA technique, update, and scoring metadata."""

    def __init__(self, cache_dir: Path = CACHE_DIR, force: bool = False, version_file: Path = VERSION_FILE):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.force = force
        self.cache_release: str | None = None
        self._release_html: str | None = None
        self.version_file = version_file
        self._last_request_time: float = 0.0


    def get_current_version(self) -> str:
        """Return the current SPARTA version string."""
        html = self._current_release_page()
        soup = BeautifulSoup(html, "lxml")
        # <h1>Update - SPARTA v3.2</h1>
        h1 = soup.find("h1")
        if h1:
            m = re.search(r"v([\d.]+)", h1.get_text())
            if m:
                return m.group(1)
        return "unknown"

    def get_last_processed_version(self) -> Optional[str]:
        """Read the last processed SPARTA version from disk."""
        if self.version_file.exists():
            data = json.loads(self.version_file.read_text(encoding="utf-8"))
            return data.get("version")
        return None

    def save_version(self, version: str) -> None:
        """Persist the processed SPARTA version."""
        self.version_file.write_text(
            json.dumps({"version": version, "updated_at": datetime.now().isoformat()}),
            encoding="utf-8",
        )


    def fetch_updates(self, version: Optional[str] = None) -> list[dict]:
        """Fetch new and modified technique ids from the updates page."""
        if version:
            url = f"{SPARTA_BASE}/resources/updates/v{version}"
            cache_key = f"updates_v{version}"
            html = self._fetch_with_cache(url, cache_key)
        else:
            html = self._current_release_page()
        soup = BeautifulSoup(html, "lxml")
        results: list[dict] = []
        seen_ids: set[str] = set()

        target_labels = {
            "new techniques": "new",
            "new sub-techniques": "new",
            "modified techniques": "modified",
            "modified sub-techniques": "modified",
            "deprecated techniques": "retired",
            "deprecated sub-techniques": "retired",
            "revoked techniques": "retired",
            "revoked sub-techniques": "retired",
        }

        for span in soup.find_all("span", class_="card-title"):
            label = span.get_text(strip=True).lower()
            change_type = target_labels.get(label)
            if not change_type:
                continue

            card = span.find_parent("div", class_="card-data")
            if not card:
                continue
            nxt = card.find_next_sibling("div", class_="card-data")
            if not nxt:
                continue
            ul = nxt.find("ul")
            if not ul:
                continue

            for li in ul.find_all("li", recursive=False):
                li_text = li.get_text(" ", strip=True)
                id_match = re.match(
                    r"\b((?:EXF|EX|PER|DE|LM|IA|RD|REC|IMP)-\d{4}(?:\.\d{2})?)\b",
                    li_text,
                )
                if id_match:
                    tech_id = id_match.group(1)
                    if tech_id in seen_ids:
                        continue
                    seen_ids.add(tech_id)
                    a_tag = li.find("a")
                    name = a_tag.get_text(strip=True) if a_tag else ""
                    results.append({
                        "id": tech_id,
                        "change_type": change_type,
                        "name": name,
                    })

        if not results:
            logger.warning("No technique entries found on the SPARTA updates page")
        return results

    def _current_release_page(self) -> str:
        if self._release_html is None:
            self._release_html = self._fetch_with_cache(f"{SPARTA_BASE}/resources/updates-current", "updates_current")
        return self._release_html


    def fetch_technique_index(self) -> list[dict]:
        """Fetch the SPARTA technique index."""
        html = self._fetch_with_cache(SPARTA_TECHNIQUE_INDEX, "technique_index")
        soup = BeautifulSoup(html, "lxml")
        results: list[dict] = []

        sidebar = soup.find("div", class_="sidenav-list")
        if not sidebar:
            logger.warning("SPARTA sidebar not found; falling back to table parser")
            return self._parse_index_from_table(soup)

        current_tactic = ""
        for div in sidebar.find_all("div", class_="sidenav-head"):
            div_id = div.get("id", "")
            parts = div_id.split("-", 1) if div_id.startswith("sparta-") else []

            if len(parts) >= 2:
                remainder = parts[1]

                tech_match = re.search(
                    r"\b((?:EXF|EX|PER|DE|LM|IA|RD|REC|IMP)-\d{4})\b", remainder
                )
                if tech_match:
                    if "." in div_id.split(tech_match.group(1))[-1]:
                        continue

                    tech_id = tech_match.group(1)
                    a_tag = div.find("a")
                    name = a_tag.get_text(strip=True) if a_tag else ""
                    results.append({
                        "id": tech_id,
                        "name": name,
                        "tactic": current_tactic,
                    })
                else:
                    label = div.find("label")
                    if label:
                        current_tactic = label.get_text(strip=True)

        return results

    def _parse_index_from_table(self, soup: BeautifulSoup) -> list[dict]:
        """Fallback parser for the SPARTA technique table."""
        results: list[dict] = []
        table = soup.find("table", class_="table-techniques")
        if not table:
            return results

        for tr in table.find_all("tr", class_="technique"):
            if "sub" in tr.get("class", []):
                continue
            tds = tr.find_all("td")
            if len(tds) >= 2:
                a_tag = tds[0].find("a")
                if a_tag:
                    href = a_tag.get("href", "")
                    id_match = re.search(
                        r"\b((?:EXF|EX|PER|DE|LM|IA|RD|REC|IMP)-\d{4})\b", href
                    )
                    if id_match:
                        tech_id = id_match.group(1)
                        name_tag = tds[1].find("a") if len(tds) > 1 else None
                        name = name_tag.get_text(strip=True) if name_tag else ""
                        results.append({
                            "id": tech_id,
                            "name": name,
                            "tactic": "",
                        })
        return results


    def fetch_technique_detail(self, technique_id: str) -> Technique:
        """Fetch and parse one SPARTA technique page."""
        url = technique_url(technique_id)
        cache_key = f"technique_{technique_id}"
        html = self._fetch_with_cache(url, cache_key)
        return self._parse_technique_page(html, technique_id)

    def _parse_technique_page(self, html: str, technique_id: str) -> Technique:
        """Parse one SPARTA technique page into a Technique object."""
        soup = BeautifulSoup(html, "lxml")

        name = ""
        h1 = soup.find("h1")
        if h1:
            name = h1.get_text(strip=True)

        description = self._description(soup)

        tactic = _tactic_from_id(technique_id)
        card_tactics = soup.find("div", id="card-tactics")
        if card_tactics:
            a_tag = card_tactics.find("a")
            if a_tag:
                t = _tactic_from_name(a_tag.get_text(strip=True))
                if t:
                    tactic = t

        sub_techniques: list[SubTechnique] = []
        seen_sub_ids: set[str] = set()
        for a_tag in soup.find_all("a", class_="subtechnique-table-item"):
            sub_id = a_tag.get("data-subtechnique_id", "").strip()
            if not sub_id or sub_id in seen_sub_ids:
                continue
            seen_sub_ids.add(sub_id)
            sub_name = ""
            tr = a_tag.find_parent("tr")
            if tr:
                tds = tr.find_all("td")
                for td in tds:
                    td_text = td.get_text(strip=True)
                    if sub_id not in td_text and td_text:
                        sub_name = td_text
                        break
            if not sub_name:
                sub_name = a_tag.get_text(strip=True)

            sub_techniques.append(SubTechnique(
                id=sub_id, name=sub_name, description=""
            ))

        risk_scores = self._parse_risk_scores(soup)

        last_modified = self._parse_metadata_field(soup, "Last Modified")

        countermeasures: list[str] = []
        cm_div = soup.find("div", id="cmDiv")
        if cm_div:
            for tr in cm_div.find_all("tr", class_="technique"):
                a_tag = tr.find("a")
                if a_tag:
                    cm_text = a_tag.get_text(strip=True)
                    tds = tr.find_all("td")
                    if len(tds) >= 2:
                        cm_name = tds[1].get_text(strip=True) if isinstance(tds[1], Tag) else ""
                        cm_text = f"{cm_text}: {cm_name}" if cm_name else cm_text
                    countermeasures.append(cm_text)

        if not name:
            logger.warning("%s: failed to parse technique name", technique_id)
        if not description:
            logger.warning("%s: failed to parse technique description", technique_id)
        if risk_scores is None:
            logger.debug("%s: NRS scores not found", technique_id)

        return Technique(
            id=technique_id,
            name=name,
            tactic=tactic,
            description=description,
            sub_techniques=sub_techniques,
            risk_scores=risk_scores,
            last_modified=last_modified,
            countermeasures=countermeasures,
        )

    def _parse_risk_scores(self, soup: BeautifulSoup) -> Optional[RiskScores]:
        """Parse Notional Risk Score values."""
        for span in soup.find_all("span", class_="card-title"):
            if "Notional Risk" in span.get_text():
                parent = span.find_parent("div", class_="card-data")
                if not parent:
                    parent = span.parent
                links = parent.find_all("a", class_="external-link") if parent else []
                if len(links) >= 3:
                    try:
                        h_val = int(links[0].get_text(strip=True))
                        m_val = int(links[1].get_text(strip=True))
                        l_val = int(links[2].get_text(strip=True))
                        h_l, h_i = self._decompose_nrs(h_val)
                        m_l, m_i = self._decompose_nrs(m_val)
                        l_l, l_i = self._decompose_nrs(l_val)
                        return RiskScores(
                            high_l=h_l, high_i=h_i,
                            med_l=m_l, med_i=m_i,
                            low_l=l_l, low_i=l_i,
                        )
                    except (ValueError, IndexError):
                        pass
        return None

    @staticmethod
    def _decompose_nrs(composite: int) -> tuple[int, int]:
        """Decompose a composite NRS value into likelihood and impact."""
        if composite <= 0:
            return (1, 1)
        for l in range(5, 0, -1):
            if composite % l == 0:
                i = composite // l
                if 1 <= i <= 5:
                    return (l, i)
        sqrt = math.isqrt(composite)
        l = min(max(sqrt, 1), 5)
        i = min(max(round(composite / l), 1), 5)
        return (l, i)

    def _parse_metadata_field(self, soup: BeautifulSoup, label: str) -> Optional[str]:
        """Parse a metadata-card field by label."""
        for span in soup.find_all("span", class_="card-title"):
            if label in span.get_text():
                parent = span.find_parent("div", class_="card-data")
                if not parent:
                    parent = span.parent
                if parent:
                    full_text = parent.get_text(strip=True)
                    value = full_text.replace(span.get_text(strip=True), "").strip()
                    if value:
                        return value
        return None


    def _fetch_with_cache(self, url: str, cache_key: str) -> str:
        """Fetch HTML with a simple JSON cache."""
        if self.cache_release and cache_key.startswith(("technique_", "subtechnique_")):
            release_key = re.sub(r"[^A-Za-z0-9.-]", "_", self.cache_release)
            cache_key = f"{cache_key}_{release_key}"
        cache_path = self.cache_dir / f"{cache_key}.json"

        if not self.force and cache_path.exists():
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            cached_at = datetime.fromisoformat(data["cached_at"])
            if datetime.now() - cached_at < timedelta(days=CACHE_TTL_DAYS):
                return data["html"]

        elapsed = time.time() - self._last_request_time
        if elapsed < REQUEST_DELAY_SEC:
            time.sleep(REQUEST_DELAY_SEC - elapsed)

        resp = self.session.get(url, timeout=30)
        resp.raise_for_status()
        self._last_request_time = time.time()

        html = resp.text

        cache_data = {
            "url": url,
            "cached_at": datetime.now().isoformat(),
            "html": html,
        }
        cache_path.write_text(
            json.dumps(cache_data, ensure_ascii=False), encoding="utf-8"
        )

        return html


    def enrich_sub_descriptions(self, technique: Technique) -> None:
        """Fetch missing sub-technique descriptions."""
        for sub in technique.sub_techniques:
            if sub.description:
                continue
            try:
                # EX-0001.01 → /technique/EX-0001/01/
                parent_id, sub_num = sub.id.rsplit(".", 1)
                url = f"{SPARTA_BASE}/technique/{parent_id}/{sub_num}/"
                cache_key = f"subtechnique_{sub.id.replace('.', '_')}"
                html = self._fetch_with_cache(url, cache_key)
                soup = BeautifulSoup(html, "lxml")
                sub.description = self._description(soup)
            except (requests.RequestException, ValueError):
                continue

    @staticmethod
    def _description(soup: BeautifulSoup) -> str:
        block = soup.find("div", class_="description-body")
        if block is None:
            return ""
        # Inline links keep their punctuation and spacing. Separate paragraphs
        # without adding a space before punctuation inside a paragraph.
        for tag in block.find_all(["p", "li", "br", "div"]):
            tag.insert_after("\n")
        return block.get_text().strip()


    def fetch_all_techniques(self, technique_ids: Optional[list[str]] = None,
                              index_data: Optional[list[dict]] = None) -> list[Technique]:
        """Fetch details for all requested techniques."""
        if technique_ids is None:
            if index_data is None:
                index_data = self.fetch_technique_index()
            technique_ids = [t["id"] for t in index_data]

        techniques: list[Technique] = []
        for tid in technique_ids:
            try:
                tech = self.fetch_technique_detail(tid)
                if index_data:
                    for idx_item in index_data:
                        if idx_item["id"] == tid and idx_item.get("tactic"):
                            t = _tactic_from_name(idx_item["tactic"])
                            if t:
                                tech.tactic = t
                            break
                techniques.append(tech)
            except requests.RequestException as e:
                logger.warning("%s collection failed: %s", tid, e)
                continue

        return techniques
