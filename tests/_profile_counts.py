"""Profila skaitlis lapā ir vienreiz (§1.5, operators 2026-11-28): skaitļu joslas
flīzē (`data-stat=<rādītājs>`), ja josla rāda šo rādītāju, citādi pašā cilnē."""
import re


def shown_count(html: str, tab: str, stat: str | None = None) -> int:
    """Rādītāja vērtība; krīt, ja tas parādās vairāk nekā vienā vietā vai nekur.
    `stat` — flīzes rādītājs, kas ir tas pats, ko skaita cilne (None = tādas flīzes nav)."""
    tiles = re.findall(rf'data-stat="{stat}">\s*<span class="pp-stat-value">([^<]+)</span>', html) if stat else []
    btn = re.search(rf'id="tab-btn-{tab}"[^>]*>\s*<span class="pp-tab-label">[^<]*</span>'
                    r'(?:<span class="pp-tab-count">([^<]+)</span>)?', html)
    assert btn, f"cilne «{tab}» nav atrasta"
    shown = tiles + ([btn.group(1)] if btn.group(1) else [])
    assert len(shown) == 1, f"«{tab}» skaitlis parādās {len(shown)} reizes: {shown}"
    return int(re.sub(r"\D", "", shown[0]))
