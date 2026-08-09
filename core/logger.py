import datetime
import os


class Logger:
    def __init__(self, log_dir: str, on_record=None):
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        self.file_path = os.path.join(
            log_dir, f"session_{datetime.datetime.now():%Y%m%d_%H%M%S}.log"
        )
        self.on_record = on_record or (lambda level, msg, ts: None)

    def log(self, message: str, level: str = "info"):
        ts = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{ts}] [{level.upper()}] {message}"
        try:
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass
        self.on_record(level, message, ts)
