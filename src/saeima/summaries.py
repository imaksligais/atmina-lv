"""Balsojuma kopsavilkuma lasāmība — mehāniskā daļa noteikumam saeima-tracker.md 3.B.

`saeima_votes.summary` lasa cilvēks bez juridiskām zināšanām, un tas pats teksts
ir katra deputāta stancē («Atbalsta: …»). 2026-12-11 mērījums: 10.12. sēdē 32 no
41 kopsavilkuma bija teikums virs 30 vārdiem un 17 sākās ar procedūru («14. Saeimas
valdības likumprojekts, ko 15. Saeimā turpina izskatīt …»), nevis ar to, kas mainās.

Vai teksts ir saprotams un atbilst dokumentam, to pārbauda cilvēks vai aģents —
šeit ir tikai tas, ko var pateikt bez dokumenta.
"""
from __future__ import annotations

import re

from src.lv_style import long_sentences

#: Viss kopsavilkums kopā ar «Šis balsojums izšķīra tikai …» teikumu.
SUMMARY_MAX_WORDS = 90

# «14. Saeimas» un «Nr. 5» nav teikuma beigas: bez šī `long_sentences()` garu
# teikumu sadala un neredz.
_NOT_SENTENCE_END = re.compile(r"(\d|\bNr)\.(?=\s+(?:Saeim|\d))")
_PARENS = re.compile(r"\([^)]*\)")
# Ar ko kopsavilkums NEDRĪKST sākties: kas to iesniedzis un kāda veida dokuments
# tas ir. «Komisijas priekšlikums noraidīt …» (T21), «Deputātu pieprasījums …»
# (/P) un «priekšlikums Nr. N» ir pats balsojamais objekts — tie ir atļauti.
_BILL_NOUN = re.compile(r"^(?:likumprojekt|lēmumprojekt|projekt)", re.IGNORECASE)
_PROCEDURE_START_WORDS = 7


def summary_readability_problems(summary: str | None) -> list[str]:
    """Kāpēc kopsavilkums ir grūti lasāms; `[]`, ja mehāniski kārtībā.

    - 'long_sentence: N vārdi «…»'  — teikums virs 30 vārdiem;
    - 'procedure_start: «…»'        — sākas ar iesniedzēju vai dokumenta veidu
                                      («Valdības likumprojekts …»), ne ar to, kas mainās;
    - 'too_long: N vārdi'           — viss teksts virs `SUMMARY_MAX_WORDS`.
    """
    text = (summary or "").strip()
    if not text or text.startswith("Kopsavilkums nav pieejams"):
        return []
    plain = _NOT_SENTENCE_END.sub(r"\1", text)
    problems = [f"long_sentence: {n} vārdi «{start}»" for n, start in long_sentences(plain)]
    first = _PARENS.sub(" ", text).split()[:_PROCEDURE_START_WORDS]
    # «Deputāta X priekšlikums Nr. 7 likumprojektam» — balso par priekšlikumu.
    object_at = next((i for i, w in enumerate(first) if w.lower().startswith("priekšlikum")), len(first))
    if re.match(r"^\d+\.\s*Saeimas?\b", text) or any(_BILL_NOUN.match(w) for w in first[:object_at]):
        problems.append(f"procedure_start: «{text[:50]}»")
    words = sum(1 for w in text.split() if any(ch.isalnum() for ch in w))
    if words > SUMMARY_MAX_WORDS:
        problems.append(f"too_long: {words} vārdi")
    return problems


def votes_summary_readability(
    db, vote_date: str
) -> tuple[int, list[tuple[int, str, list[str]]]]:
    """saeima-tracker Step 5 vārti: sēdes kopsavilkumu lasāmība.

    Atgriež `(checked, problems)`: `checked` = šī `vote_date` balsojumi ar
    kopsavilkumu bez klātbūtnes reģistrācijām (saucējs), `problems` =
    `[(id, motif, [iemesls, …])]`. Trūkstošu kopsavilkumu ķer
    `bill_votes_missing_summary()`.
    """
    from src.saeima.votes import REGISTRATION_MOTIF_PREFIX

    rows = [
        r for r in db.execute(
            "SELECT id, motif, summary FROM saeima_votes"
            " WHERE vote_date = ? AND summary IS NOT NULL ORDER BY id",
            (vote_date,),
        ).fetchall()
        if not (r[1] or "").startswith(REGISTRATION_MOTIF_PREFIX)
    ]
    problems = [(r[0], r[1], p) for r in rows if (p := summary_readability_problems(r[2]))]
    return len(rows), problems
