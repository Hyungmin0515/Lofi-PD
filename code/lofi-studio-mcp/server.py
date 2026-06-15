import os
import io
import sys
import time
import uuid
import urllib.request

# FastMCP stdio 모드에서 stdout은 JSON-RPC 프로토콜 전용 채널이다.
# 여기에 일반 log(stdout)를 쓰면 프로토콜이 깨져 'Connection closed'가 발생한다.
# 모든 로그는 반드시 stderr로 보낸다.
def log(*args, **kwargs):
    kwargs["file"] = sys.stderr
    kwargs.setdefault("flush", True)
    print(*args, **kwargs)
import scipy.io.wavfile
import ffmpeg
from fastmcp import FastMCP
from dotenv import load_dotenv

# torch는 로컬 fallback에서만 필요 — Replicate 경로에선 import 안 해도 되게 지연 로드
try:
    import torch
except Exception:
    torch = None

# Load environment variables
dotenv_path = os.path.join(os.path.dirname(__file__), '..', '.env')
load_dotenv(dotenv_path)

mcp = FastMCP("LofiStudio")

# We will save outputs to a local "output" folder
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'output')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ===== 백엔드 선택 =====
# REPLICATE_API_TOKEN 이 있으면 Replicate(외부 API)로 생성 → 빠르고 timeout 거의 없음.
# 없으면 로컬 torch(MusicGen/SDXL)로 fallback.
REPLICATE_TOKEN = os.getenv("REPLICATE_API_TOKEN", "").strip()
USE_REPLICATE = bool(REPLICATE_TOKEN)

def free_memory():
    if torch is not None and torch.cuda.is_available():
        torch.cuda.empty_cache()

def _download(url: str, suffix: str, max_retries: int = 4) -> str:
    """Replicate 결과 URL을 로컬 output 폴더로 다운로드하고 경로 반환. (읽기 타임아웃 시 재시도)"""
    out = os.path.join(OUTPUT_DIR, f"{suffix}_{uuid.uuid4().hex[:8]}{os.path.splitext(url.split('?')[0])[1] or ''}")
    last_err = None
    for attempt in range(max_retries):
        try:
            urllib.request.urlretrieve(url, out)
            return out
        except Exception as e:
            last_err = e
            log(f"[Download] 실패, 4s 대기 후 재시도 ({attempt+1}/{max_retries}): {str(e)[:120]}")
            time.sleep(4)
    raise last_err

def _replicate_url(output) -> str:
    """replicate.run() 결과를 URL 문자열로 정규화 (FileOutput / list / str 모두 처리)."""
    # 최신 클라이언트는 FileOutput 객체나 그 리스트를 반환
    if isinstance(output, list):
        output = output[0]
    # FileOutput 은 .url 속성 또는 str() 로 URL
    url = getattr(output, "url", None)
    if url:
        return url
    return str(output)

def _replicate_run(model: str, inp: dict, max_retries: int = 6):
    """
    replicate.run 호출 + 429(rate limit) 자동 재시도.
    크레딧 < $5 일 때 분당 6회 제한이 걸린다. 단, 백오프 총합이 MCP 연결 타임아웃을
    넘으면 'Connection closed'가 나므로 짧고 고정된 간격(11초)으로 재시도한다.
    (11초 * 6 = 66초 — MCP 연결 유지 한계 내)
    """
    import replicate
    client = replicate.Client(api_token=REPLICATE_TOKEN)
    last_err = None
    for attempt in range(max_retries):
        try:
            return client.run(model, input=inp)
        except Exception as e:
            msg = str(e)
            last_err = e
            low = msg.lower()
            if "429" in msg or "throttled" in low or "rate limit" in low:
                log(f"[Replicate] rate limited, 11s 대기 후 재시도 ({attempt+1}/{max_retries})")
                time.sleep(11)
                continue
            if "nsfw" in low:
                # SDXL NSFW 필터 오탐 — 시드를 바꿔 즉시 재시도 (멀쩡한 프롬프트도 가끔 걸림)
                log(f"[Replicate] NSFW 오탐, 시드 변경 후 재시도 ({attempt+1}/{max_retries})")
                inp = dict(inp)
                inp["seed"] = uuid.uuid4().int % 2_000_000_000
                time.sleep(2)
                continue
            if ("timed out" in low or "timeout" in low or "read operation" in low
                    or "connection" in low or "temporarily unavailable" in low
                    or "remote end closed" in low or "reset by peer" in low):
                # 일시적 네트워크 읽기 타임아웃/연결 오류 — 재시도 (cron 실행 시 간헐 발생)
                log(f"[Replicate] 네트워크 타임아웃/오류, 6s 대기 후 재시도 ({attempt+1}/{max_retries}): {msg[:120]}")
                time.sleep(6)
                continue
            raise
    raise last_err

def generate_lofi_audio(prompt: str, duration: int = 15) -> str:
    """
    Generates a Lofi chillhop audio track. Replicate(API) 우선, 없으면 로컬.
    Returns the absolute path to the generated audio file.
    """
    if USE_REPLICATE:
        log(f"[Audio/Replicate] Generating: {prompt}")
        output = _replicate_run(
            "meta/musicgen:671ac645ce5e552cc63a54a2bbff63fcf798043055d2dac5fc9e36a837eedcfb",
            {
                "prompt": prompt,
                "duration": duration,
                "model_version": "stereo-large",
                "output_format": "wav",
                "normalization_strategy": "loudness",
            },
        )
        url = _replicate_url(output)
        path = _download(url, "audio")
        log(f"[Audio/Replicate] Done: {path}")
        return path

    # ---- 로컬 fallback (MusicGen) ----
    log(f"[Audio/Local] Generating audio for prompt: {prompt}")
    from transformers import AutoProcessor, MusicgenForConditionalGeneration
    
    # Load model to GPU if available, else CPU
    device = "cuda" if torch.cuda.is_available() else "cpu"
    
    # Using musicgen-small to save VRAM
    processor = AutoProcessor.from_pretrained("facebook/musicgen-small")
    model = MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-small")
    model.to(device)
    
    inputs = processor(
        text=[prompt],
        padding=True,
        return_tensors="pt",
    ).to(device)
    
    # Calculate max_new_tokens for the requested duration.
    # MusicGen generates 50 tokens per second of audio.
    max_new_tokens = int(duration * 50)
    
    with torch.no_grad():
        audio_values = model.generate(**inputs, max_new_tokens=max_new_tokens)
    
    sampling_rate = model.config.audio_encoder.sampling_rate
    audio_data = audio_values[0, 0].cpu().numpy()
    
    # Free VRAM
    del model
    del processor
    free_memory()
    
    output_filename = os.path.join(OUTPUT_DIR, f"audio_{uuid.uuid4().hex[:8]}.wav")
    scipy.io.wavfile.write(output_filename, rate=sampling_rate, data=audio_data)
    
    log(f"[Audio] Generation complete: {output_filename}")
    return output_filename

def generate_lofi_visual(prompt: str) -> str:
    """
    Generates a high-quality aesthetic anime-style or cyberpunk Lofi background image.
    Returns the absolute path to the generated .png file.
    Args:
        prompt: Description of the image (e.g., "anime style, rainy night, neon tokyo, cozy room, lo-fi girl studying, 4k, masterpiece")
    """
    if USE_REPLICATE:
        log(f"[Visual/Replicate] Generating: {prompt}")
        enhanced = f"masterpiece, best quality, aesthetic, anime style, lofi, {prompt}"
        output = _replicate_run(
            "stability-ai/sdxl:7762fd07cf82c948538e41f63f77d685e02b063e37e496e96eefd46c929f9bdc",
            {
                "prompt": enhanced,
                "negative_prompt": "worst quality, low quality, ugly, deformed, text, watermark",
                "width": 1344,   # SDXL 친화적 16:9 (1344x768) → render에서 1280x720으로 정렬
                "height": 768,
                "num_inference_steps": 25,
                "guidance_scale": 7.5,
            },
        )
        url = _replicate_url(output)
        path = _download(url, "visual")
        log(f"[Visual/Replicate] Done: {path}")
        return path

    # ---- 로컬 fallback (SDXL/Dreamshaper) ----
    log(f"[Visual/Local] Generating visual for prompt: {prompt}")
    from diffusers import AutoPipelineForText2Image
    
    # We use SD 1.5 based model for fast/low-vram generation.
    device = "cuda" if torch.cuda.is_available() else "cpu"
    pipeline = AutoPipelineForText2Image.from_pretrained(
        "Lykon/dreamshaper-8",
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        use_safetensors=True
    )

    # RTX 4060 8GB: load the whole pipeline straight onto the GPU.
    # (enable_model_cpu_offload made every step shuttle weights GPU<->CPU = ~4s/step.
    #  Full-GPU SD1.5 is ~0.1s/step. Only fall back to offload if VRAM is tight.)
    if torch.cuda.is_available():
        try:
            pipeline = pipeline.to("cuda")
        except RuntimeError:
            # OOM fallback — keep it working on smaller cards
            pipeline.enable_model_cpu_offload()

    # Enhance prompt for lofi aesthetic automatically
    enhanced_prompt = f"masterpiece, best quality, aesthetic, anime style, {prompt}"
    negative_prompt = "worst quality, low quality, ugly, deformed, text, watermark"

    image = pipeline(
        prompt=enhanced_prompt,
        negative_prompt=negative_prompt,
        num_inference_steps=20,
        guidance_scale=7.5
    ).images[0]
    
    # Free VRAM
    del pipeline
    free_memory()
    
    output_filename = os.path.join(OUTPUT_DIR, f"visual_{uuid.uuid4().hex[:8]}.png")
    image.save(output_filename)
    
    log(f"[Visual] Generation complete: {output_filename}")
    return output_filename

def render_video(image_path: str, audio_path: str, output_name: str = "lofi_mv",
                 target_duration: int = 300) -> str:
    """
    Renders the final Music Video.
    - 짧은 음원을 target_duration(기본 5분=300초) 만큼 **반복(loop)** 시켜 끝까지 음악이 나오게 한다.
    - 정지 이미지를 16:9 가로(1280x720)로 패딩해서 YouTube가 Shorts 가 아닌 **일반 영상**으로 인식하게 한다.
    Args:
        image_path: 생성된 비주얼 .png 절대경로
        audio_path: 생성된 오디오 .wav 절대경로 (짧아도 됨 — 자동 루프)
        output_name: 출력 파일 베이스 이름
        target_duration: 최종 영상 길이(초). 기본 300초(5분).
    """
    log(f"[Render] Starting video render for {output_name} (target {target_duration}s)...")
    output_filename = os.path.join(OUTPUT_DIR, f"{output_name}_{uuid.uuid4().hex[:8]}.mp4")

    ffmpeg_path = os.getenv("FFMPEG_PATH", "ffmpeg")

    import subprocess
    # 핵심:
    #  -loop 1            : 정지 이미지를 무한 반복 입력
    #  -stream_loop -1    : 오디오를 무한 반복 입력 (음원이 짧아도 끝까지 채움)
    #  -t target_duration : 최종 길이를 정확히 target_duration 으로 컷
    #  scale+pad → 1280x720 (16:9 가로) : Shorts 회피, 일반 영상으로 업로드됨
    #  (Ken Burns/zoompan 모션은 일단 제거 — 정지 이미지)
    vf = ("scale=1280:720:force_original_aspect_ratio=decrease,"
          "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,format=yuv420p")
    cmd = [
        ffmpeg_path, "-y",
        "-loop", "1", "-framerate", "2", "-i", image_path,   # 정지 이미지 무한 루프
        "-stream_loop", "-1", "-i", audio_path,              # 오디오 무한 루프
        "-t", str(target_duration),                          # 최종 길이 컷
        "-vf", vf,
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "24",
        "-c:a", "aac", "-b:a", "192k",
        output_filename,
    ]
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        err = (proc.stderr or "")[-1500:]
        log(f"[Render] FFmpeg failed (rc={proc.returncode}): {err}")
        raise Exception(f"Video rendering failed: {err}")

    log(f"[Render] Video rendering complete: {output_filename}")
    return output_filename

def _pipeline_impl(prompt: str) -> str:
    """실제 생성 파이프라인 (동기, 백그라운드 스레드에서 실행됨)."""
    log(f"========== STARTING UNIFIED VIDEO PIPELINE ==========")
    log(f"[Pipeline] Prompt: {prompt}")

    # 1. Generate Visual
    image_path = generate_lofi_visual(prompt)

    # 크레딧 < $5 일 때 burst=1 제한 → 연속 호출이 throttle 된다.
    if USE_REPLICATE:
        log("[Pipeline] rate-limit 회피용 11s 대기 (image -> audio)")
        time.sleep(11)

    # 2. Generate Audio — 30초 음원 생성 (5분 영상에서 루프 반복 티가 덜 나게)
    audio_prompt = f"lofi chillhop beat, relaxing, {prompt}"
    audio_path = generate_lofi_audio(audio_prompt, duration=30)

    # 3. Render Video — 5분(300초) 영상, 음원은 끝까지 루프, 16:9 가로(일반영상)
    video_path = render_video(image_path, audio_path, target_duration=300)

    log(f"========== UNIFIED VIDEO PIPELINE COMPLETE ==========")
    return video_path

# ===== 비동기 job 관리 =====
# create_lofi_music_video 가 60초+ 걸리면 OpenClaw 게이트웨이의 MCP 호출 timeout(~60초)에
# 걸려 에이전트가 '실패'로 오인한다. 그래서 생성을 백그라운드 스레드로 돌리고
# 도구는 즉시 job_id 를 반환한다(timeout 회피). 완료는 check_video_status 로 확인.
import threading
_jobs = {}   # job_id -> {"status": "running"|"done"|"error", "path": str, "error": str, "prompt": str}

def _run_job(job_id: str, prompt: str):
    try:
        path = _pipeline_impl(prompt)
        _jobs[job_id] = {"status": "done", "path": path, "error": "", "prompt": prompt}
        log(f"[Job {job_id}] done -> {path}")
    except Exception as e:
        _jobs[job_id] = {"status": "error", "path": "", "error": str(e)[:300], "prompt": prompt}
        log(f"[Job {job_id}] error: {e}")

@mcp.tool()
def create_lofi_music_video(prompt: str) -> str:
    """
    Lofi 뮤직비디오 생성을 **백그라운드로 시작**하고 즉시 반환한다 (생성은 1~2분 걸림).
    이 도구는 기다리지 않는다 — job_id 를 즉시 돌려준다.
    그 다음 check_video_status(job_id) 로 완료 여부를 확인하라.
    완료되면 upload_to_youtube 로 업로드한다 (경로는 자동으로 최신 영상 사용).

    Args:
        prompt: 분위기/테마 한 문장 (예: "비 내리는 도쿄 네온사인 사이버펑크 lofi")
    Returns:
        "job_id: <id> | status: started" 형식 문자열.
    """
    job_id = uuid.uuid4().hex[:8]
    _jobs[job_id] = {"status": "running", "path": "", "error": "", "prompt": prompt}
    t = threading.Thread(target=_run_job, args=(job_id, prompt), daemon=True)
    t.start()
    log(f"[Job {job_id}] started (prompt: {prompt})")
    return (f"job_id: {job_id} | status: started | "
            f"영상 생성을 백그라운드에서 시작했습니다. ~1-2분 후 check_video_status(\"{job_id}\") 로 확인하세요.")

@mcp.tool()
def check_video_status(job_id: str) -> str:
    """
    create_lofi_music_video 로 시작한 영상 생성 작업의 상태를 확인한다.

    Args:
        job_id: create_lofi_music_video 가 반환한 job_id. 모르면 "latest" 를 넣으면 가장 최근 작업을 본다.
    Returns:
        running / done(+경로) / error(+사유) 상태 문자열.
    """
    if job_id in ("latest", "last", "") or job_id not in _jobs:
        if not _jobs:
            return "status: no_jobs | 아직 시작된 영상 작업이 없습니다."
        job_id = list(_jobs.keys())[-1]
    j = _jobs[job_id]
    if j["status"] == "running":
        return f"job_id: {job_id} | status: running | 아직 생성 중입니다. 잠시 후 다시 확인하세요."
    if j["status"] == "done":
        return f"job_id: {job_id} | status: done | path: {j['path']} | 이제 upload_to_youtube 로 업로드하세요."
    return f"job_id: {job_id} | status: error | {j['error']}"

def _latest_mp4() -> str:
    """output 폴더에서 가장 최근 생성된 .mp4 경로 반환 (없으면 빈 문자열)."""
    import glob
    mp4s = glob.glob(os.path.join(OUTPUT_DIR, "*.mp4"))
    if not mp4s:
        return ""
    return max(mp4s, key=os.path.getmtime)

# 업로드 신선도 한계: Lofi MV 는 생성 직후 곧바로 업로드된다.
# 이보다 오래된 mp4 는 '이번에 새로 만든 영상'이 아니므로 업로드를 거부한다
# (예전 영상이 그대로 재업로드되던 버그 방지).
_MAX_VIDEO_AGE_SEC = 30 * 60  # 30분

@mcp.tool()
def upload_to_youtube(video_path: str, title: str, description: str) -> str:
    """
    Uploads a freshly rendered Lofi video to YouTube (public).
    Returns the YouTube Video URL.

    Args:
        video_path: 방금 생성한 영상의 **정확한 .mp4 경로**.
                    반드시 check_video_status 가 done 으로 돌려준 path 를 그대로 넣어라.
                    "latest" 는 방금 만든 영상이 있을 때만 비상용으로 허용되며,
                    30분보다 오래된 영상은 업로드가 거부된다(옛날 영상 재업로드 방지).
        title: Title of the YouTube video (이모지 없이).
        description: Description of the YouTube video.
    """
    log(f"[YouTube] Starting upload for {title}... (requested path: {video_path})")

    # ---- 경로 결정 ----
    # 명시 경로가 유효(.mp4 + 실제 존재)하면 그대로 쓴다.
    # 비었거나 "latest" 류이거나 무효면 output 폴더 최신 mp4 로 보정한다.
    explicit_ok = (
        bool(video_path)
        and str(video_path).strip().lower() not in ("latest", "auto", "last", "")
        and os.path.exists(video_path)
        and str(video_path).lower().endswith(".mp4")
    )
    if not explicit_ok:
        fallback = _latest_mp4()
        if not fallback:
            return ("Error: 업로드할 mp4 를 찾을 수 없습니다. 먼저 create_lofi_music_video 로 "
                    "영상을 생성하세요. (output 폴더에 .mp4 없음)")
        log(f"[YouTube] 경로 '{video_path}' 무효 → 최신 영상으로 보정: {fallback}")
        video_path = fallback

    # ---- 신선도 가드: 옛날 영상 재업로드 차단 ----
    try:
        age_sec = time.time() - os.path.getmtime(video_path)
    except OSError:
        age_sec = 0
    if age_sec > _MAX_VIDEO_AGE_SEC:
        return ("Error: 대상 영상이 너무 오래되었습니다 "
                f"({int(age_sec // 60)}분 전 생성: {os.path.basename(video_path)}). "
                "방금 만든 새 영상이 아니므로 업로드를 거부합니다. "
                "먼저 create_lofi_music_video 로 새 영상을 만든 뒤, "
                "check_video_status 가 done 으로 준 경로로 업로드하세요.")

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    token_path = os.getenv("YOUTUBE_OAUTH_TOKEN_PATH", os.path.join(os.path.dirname(__file__), "..", "credentials", "youtube_oauth_token.json"))

    if not os.path.exists(token_path):
        return f"Error: YouTube OAuth token not found at {token_path}. Please complete OAuth flow first."

    creds = Credentials.from_authorized_user_file(token_path, ['https://www.googleapis.com/auth/youtube.upload'])

    # Access token은 1시간이면 만료됨. refresh_token으로 자동 갱신하고 파일에 다시 저장한다.
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                with open(token_path, 'w') as f:
                    f.write(creds.to_json())
                log("[YouTube] Access token refreshed and saved.")
            except Exception as e:
                return f"Error: failed to refresh YouTube token ({e}). Re-run the OAuth flow."
        else:
            return "Error: YouTube credentials invalid and no refresh_token. Re-run the OAuth flow."

    youtube = build('youtube', 'v3', credentials=creds)
    
    body = {
        'snippet': {
            'title': title,
            'description': description,
            'tags': ['lofi', 'chillhop', 'ai generated', 'music video'],
            'categoryId': '10' # Music
        },
        'status': {
            'privacyStatus': 'public', # 공개 영상으로 업로드
            'selfDeclaredMadeForKids': False
        }
    }
    
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    
    request = youtube.videos().insert(
        part=','.join(body.keys()),
        body=body,
        media_body=media
    )
    
    response = None
    try:
        response = request.execute()
    except Exception as e:
        return f"Error during YouTube upload: {str(e)}"
        
    video_id = response.get('id')
    url = f"https://www.youtube.com/watch?v={video_id}"
    log(f"[YouTube] Upload complete: {url}")
    return url

if __name__ == "__main__":
    mcp.run()
