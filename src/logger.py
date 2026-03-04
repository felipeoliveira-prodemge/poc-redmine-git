import logging
import os
from logging.handlers import RotatingFileHandler

def get_logger(name: str, log_dir: str) -> logging.Logger:
    """
    Configura logger com RotatingFileHandler e formatação padronizada.
    """
    try:
        os.makedirs(log_dir, exist_ok=True)
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            ch = logging.StreamHandler()
            ch.setLevel(logging.INFO)
            fmt = logging.Formatter(
                "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
            )
            ch.setFormatter(fmt)
            logger.addHandler(ch)

            fh = RotatingFileHandler(
                os.path.join(log_dir, "app.log"),
                maxBytes=2_000_000,
                backupCount=5,
                encoding="utf-8"
            )
            fh.setLevel(logging.INFO)
            fh.setFormatter(fmt)
            logger.addHandler(fh)

        return logger
    except Exception as e:
        raise RuntimeError(f"[Logger] Falha ao configurar logs: {e}") from e
