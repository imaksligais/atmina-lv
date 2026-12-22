# Video ingest — uzstādīšana un plūsma

§ 1–4 ir vienreizējā uzstādīšana, § 5 — plūsma katram video.

**Python pakotnes (kopš 2026-11-10 atsevišķi no `requirements.txt`):** `.venv/Scripts/python.exe -m pip install -r requirements-video.txt`.

## 1. ffmpeg

yt-dlp un pydub atkarība.

**Windows:**
```powershell
winget install --id=Gyan.FFmpeg
# vai
choco install ffmpeg
```

**macOS / Linux:** `brew install ffmpeg` / pakotņu menedžeris.

Verificē:
```bash
ffmpeg -version
```

## 2. HuggingFace token

pyannote (4.x, `speaker-diarization-community-1`) prasa autentifikāciju.

1. Akceptē lietošanas noteikumus uz https://huggingface.co/pyannote/speaker-diarization-community-1
2. Ģenerē tokenu: https://huggingface.co/settings/tokens (read access pietiek)
3. Saglabā:

```bash
# Variants A — fails (preferred, gitignored)
mkdir -p data
echo '{"token": "hf_yourtoken"}' > data/hf_token.json

# Variants B — env var
export HUGGINGFACE_TOKEN=hf_yourtoken
```

## 3. CUDA / GPU

```bash
.venv/Scripts/python.exe -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'no cuda')"
```

Bez GPU viss strādā (noklusējums), tikai lēnāk (ASR ~2.3× reāllaiks uz CPU).

**Uz datora ar GPU:**
- **Diarizācija** GPU paņem automātiski, ja `torch.cuda.is_available()` (pyannote caur torch — droši).
- **ASR** GPU ir apzināts opt-in: `VIDEO_INGEST_DEVICE=cuda` (ctranslate2 ar nesaderīgu cuDNN nokrīt ar exit 127, tāpēc auto-detekcijas nav). ctranslate2 4.8.x = CUDA 12 + cuDNN 9 būve.
- `VIDEO_INGEST_DEVICE` ietekmē ABAS stadijas: `cuda` / `cpu` / nesetots (= ASR cpu, diarize auto).
- **Windows GPU:** PyPI `torch==2.13.0` ir CPU-only wheel — CUDA būvei instalē no `https://download.pytorch.org/whl/cu126` indeksa (Linux PyPI torch CUDA nāk līdzi pēc noklusējuma).

**Darbs no cita datora (GPU kaste ↔ galvenā mašīna):** smagās stadijas (fetch/ASR/diarize/align) ir tīri failu-bāzētas — visi artefakti dzīvo `.scratch/videos/<slug>/`. Var palaist `fetch` uz GPU kastes, pārkopēt darbvietas mapi uz galveno mašīnu un tur izpildīt `finalize` (tas vienīgais raksta DB). Vienreizējais setup uz jaunās mašīnas: ffmpeg (§1), HF tokens (§2 — `data/hf_token.json` ir gitignored, jāpārnes ar roku vai env var; gate akcepts ir konta līmenī, atkārtoti nav jāakceptē).

## 4. Pirmā palaišana

Pirmā `.venv/Scripts/python.exe -m src.video_ingest fetch ...` lejupielādēs:
- faster-whisper large-v3 INT8 (~1.6 GB) → `~/.cache/whisper/`
- pyannote/speaker-diarization-community-1 → `~/.cache/huggingface/`

Pēc tam ātri.

**NB (Windows):** `speechbrain` NEDRĪKST būt instalēts venv (skat. piezīmi `requirements-video.txt`), un torchcodec FFmpeg-shared-DLL prasība ir apieta kodā — `diarize.py` padod pipeline'am jau dekodētu waveform caur `soundfile`.

## 5. Plūsma (4 fāzes)

> **Statuss:** produkcijā nekad nav izmantots — `SELECT COUNT(*) FROM documents WHERE platform='video'` = **0** (2026-12-21). Vienīgais E2E tests (2026-07-22, 2 minūšu klips ar karstu pārrunāšanos) pierādīja vārtus: `@video-extractor` atribūcijas stop-gate neļāva neko saglabāt. Veiksmīgais ceļš nav pierādīts. Diarizācija uz karstas pārrunāšanās jauc runātāju robežas, tāpēc pirmajam īstajam ingestam izvēlies mierīgu interviju, ne debašu klipu (CLAUDE.md Data Contract #13; `backlog/avoti.md` § Video ingest).

Plūsma ir manuāla: video URL vai failu iedod ar roku.

**1. Fetch**

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m src.video_ingest fetch <url|path> [--slug NAME]
```

Lejupielādē video, izvelk audio, transkribē ar Whisper, diarizē ar pyannote un izveido `.scratch/videos/<slug>/` ar `transcript.json`, `diarized.json`, `samples/speaker-{A..N}.mp3`, `suggested_speakers.json`.

**2. Runātāju sasaiste (manuāli)**

Apskati `suggested_speakers.json`. Ja kādam runātājam confidence < 0.7, noklausies viņa `samples/speaker-X.mp3` un labo sasaisti. Saglabā kā `speakers.json`:

```json
{
  "A": {"pid": 3, "handle": "SlesersAinars", "confidence": 0.95, "evidence": "self-introduction"},
  "B": {"pid": null, "handle": "host", "confidence": 0.8, "evidence": "TV vadītājs"}
}
```

> **Balss paraugi nesargā no diarizācijas robežu kļūdām (2026-07-22).** Karstā pārrunāšanās transkripta bloki var saturēt NEPAREIZĀ runātāja tekstu, lai gan sasaiste ir pareiza. Pirms finalize izlasi `aligned.json` pēc satura: ministra pirmās personas frāzes zem `@host` vai «Jūs sakāt…» zem politiķa = stop, labo vai izvēlies citu avotu. `@video-extractor` šādus gadījumus apturēs, bet lētāk tos pamanīt pirms rakstīšanas DB.

**3. Finalize** — pārbauda `speakers.json`, raksta `documents` rindu ar `platform='video'` un `document_politicians` saites. Idempotents.

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m src.video_ingest finalize <slug>
```

**4. Pozīciju ekstrakcija** Claude sesijā ar `@video-extractor` — [agenti/video-extractor.md](agenti/video-extractor.md) § Kā izsaukt.

**Stāvokļa pārbaude:** `.venv/Scripts/python.exe -m src.video_ingest status <slug>` → `FETCHING`, `TRANSCRIBED`, `DIARIZED`, `MAPPED` vai `FINALIZED`.

**Laiks (1 h debašu video, GTX 1060):** kopā ~50–90 min, no tā Whisper 30–60 min, runātāju sasaiste 5–10 min, pārējais dažas minūtes.
