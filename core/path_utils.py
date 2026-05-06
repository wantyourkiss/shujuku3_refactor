from pathlib import Path


def resolve_existing_dir(path_text: str) -> Path:
    # 统一做绝对路径解析，避免相对路径在不同启动目录下行为不一致。
    path = Path(path_text).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        raise FileNotFoundError(f"目录不存在: {path}")
    return path


def ensure_dir(path_text: str) -> Path:
    # 用于初始化工作目录，目录不存在时自动创建。
    path = Path(path_text).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_child(base_dir: Path, child_name: str) -> Path:
    # 防止通过 ../ 等路径穿越访问 base_dir 之外的目录。
    child = (base_dir / child_name).resolve()
    base = base_dir.resolve()
    if child == base:
        raise ValueError("非法路径: 目标路径不能与基目录相同")
    if base not in child.parents:
        raise ValueError(f"非法路径: {child}")
    return child
