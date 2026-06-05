import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
DASHSCOPE_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/api/v1"
)

OSS_BUCKET = os.getenv("OSS_BUCKET", "")
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "oss-cn-hangzhou.aliyuncs.com")
OSS_ACCESS_KEY_ID = os.getenv("OSS_ACCESS_KEY_ID", "")
OSS_ACCESS_KEY_SECRET = os.getenv("OSS_ACCESS_KEY_SECRET", "")
OSS_PREFIX = os.getenv("OSS_PREFIX", "wanx/")

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "10"))
TASK_TIMEOUT_SECONDS = int(os.getenv("TASK_TIMEOUT_SECONDS", "1800"))

MODEL = "wan2.7-videoedit"

OUTPUTS_DIR = ROOT / "outputs"
DATA_DIR = ROOT / "data"
STATIC_DIR = ROOT / "static"
DB_PATH = DATA_DIR / "tasks.db"

for d in (OUTPUTS_DIR, DATA_DIR, STATIC_DIR):
    d.mkdir(parents=True, exist_ok=True)

DEFAULT_PROMPT = (
    "严格用参考图中的人物整体替换视频中的人物。"
    "替换后的人物身份必须与参考图完全一致,包括脸型、五官、"
    "面部特征、肤色、发型、发色、身材比例与服装造型,"
    "必须是参考图中的同一个人。"
    "保留原视频的动作、姿态、表情、镜头运动、构图、光照与背景不变,"
    "人物在画面中的位置、朝向与时序也保持一致。"
)
DEFAULT_NEGATIVE_PROMPT = (
    "与参考图不像, 不同的人, 另一个人, 多个人物, "
    "面部变形, 五官扭曲, 身材比例错误, 服装不一致, "
    "模糊, 失真, 闪烁, 边缘伪影, 拼接痕迹, "
    "改变动作, 改变姿态, 改变背景, 改变镜头"
)
