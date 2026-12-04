"""Build and write the four EDA artifacts to explicitly selected paths."""

import csv
import json
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from src.audit.clean import CLEAN_COLUMNS, EXCLUDED_COLUMNS, CleanOrder, ExcludedOrder, summarize_revenue


def build_outputs(
    directory: Path, clean: list[CleanOrder], excluded: list[ExcludedOrder]
) -> dict[Path, bytes]:
    """Serialize the three required data files without changing the filesystem."""
    clean_csv = StringIO(newline="")
    writer = csv.writer(clean_csv, lineterminator="\n")
    writer.writerow(CLEAN_COLUMNS)
    writer.writerows((row.order_id, row.customer_id, row.revenue_vnd) for row in clean)

    excluded_csv = StringIO(newline="")
    writer = csv.writer(excluded_csv, lineterminator="\n")
    writer.writerow(EXCLUDED_COLUMNS)
    writer.writerows((row.row, row.order_id, row.reason) for row in excluded)

    summary = json.dumps(summarize_revenue(clean), ensure_ascii=False, indent=2) + "\n"
    return {
        directory / "clean.csv": clean_csv.getvalue().encode(),
        directory / "excluded.csv": excluded_csv.getvalue().encode(),
        directory / "summary.json": summary.encode(),
    }


def verify_destinations(
    destinations: list[Path], *, protected: tuple[Path, ...], overwrite: bool
) -> None:
    """Reject duplicate targets, sources, directories and unintended overwrites."""
    resolved = [path.resolve() for path in destinations]
    if len(set(resolved)) != len(resolved) or set(resolved).intersection(path.resolve() for path in protected):
        raise ValueError("Đường dẫn xuất phải khác nhau và khác tệp đầu vào, tệp cấu hình.")
    for path in destinations:
        if path.is_dir():
            raise ValueError(f"Đường dẫn xuất là thư mục: {path}.")
        if not overwrite and (path.exists() or path.is_symlink()):
            raise FileExistsError(f"{path} đã tồn tại. Chọn đường dẫn mới hoặc thêm --overwrite.")


def write_artifacts(files: dict[Path, bytes], *, overwrite: bool) -> None:
    """Write new files exclusively or stage replacements before overwriting."""
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite:
        created: list[Path] = []
        try:
            for path, payload in files.items():
                with path.open("xb") as output:
                    created.append(path)
                    output.write(payload)
        except OSError:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return

    staged: dict[Path, Path] = {}
    try:
        for path, payload in files.items():
            with NamedTemporaryFile(dir=path.parent, delete=False) as output:
                staged[path] = Path(output.name)
                output.write(payload)
        for path, temporary in staged.items():
            temporary.replace(path)
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)
