
from pathlib import Path
import pandas as pd

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data_raw"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# Reports
file_records = []
column_records = []
error_records = []


def read_csv_safely(file_path):
    """Try common encodings when reading CSV files."""
    for encoding in ["utf-8-sig", "utf-8", "cp1252", "latin1"]:
        try:
            return pd.read_csv(file_path, encoding=encoding)
        except UnicodeDecodeError:
            continue

    raise ValueError("Could not identify CSV encoding")


def profile_dataframe(df, file_path, sheet_name=""):
    """Collect dataset and column quality information."""

    file_name = str(file_path.relative_to(RAW_DIR))

    file_records.append({
        "File": file_name,
        "Sheet": sheet_name,
        "Rows": len(df),
        "Columns": len(df.columns),
        "Duplicate Rows": int(df.duplicated().sum()),
        "Total Missing Values": int(df.isna().sum().sum()),
        "Missing Percentage": round(
            df.isna().sum().sum() / (df.size) * 100, 2
        ) if df.size else 0
    })

    for column in df.columns:
        missing = int(df[column].isna().sum())

        column_records.append({
            "File": file_name,
            "Sheet": sheet_name,
            "Column": str(column),
            "Data Type": str(df[column].dtype),
            "Missing Values": missing,
            "Missing Percentage": round(
                missing / len(df) * 100, 2
            ) if len(df) else 0,
            "Unique Values": int(df[column].nunique()),
            "Sample Values": str(
                df[column].dropna().head(3).tolist()
            )
        })


def main():
    if not RAW_DIR.exists():
        print("ERROR: data_raw folder was not found!")
        return

    files = [
        p for p in RAW_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in [".csv", ".xlsx"]
    ]

    print(f"Found {len(files)} data files.")
    print("-" * 50)

    for index, file_path in enumerate(files, start=1):
        print(f"[{index}/{len(files)}] Processing: {file_path.name}")

        try:
            if file_path.suffix.lower() == ".csv":
                df = read_csv_safely(file_path)
                profile_dataframe(df, file_path)

            elif file_path.suffix.lower() == ".xlsx":
                excel_file = pd.ExcelFile(file_path)

                for sheet in excel_file.sheet_names:
                    df = pd.read_excel(
                        file_path,
                        sheet_name=sheet
                    )
                    profile_dataframe(df, file_path, sheet)

        except Exception as error:
            error_records.append({
                "File": str(file_path.relative_to(RAW_DIR)),
                "Error": str(error)
            })
            print(f"ERROR: {error}")

    # Convert results to DataFrames
    files_df = pd.DataFrame(file_records)
    columns_df = pd.DataFrame(column_records)
    errors_df = pd.DataFrame(error_records)

    # Export Excel report
    report_path = REPORT_DIR / "data_profiling_report.xlsx"

    with pd.ExcelWriter(report_path, engine="openpyxl") as writer:
        files_df.to_excel(
            writer, sheet_name="File Summary", index=False
        )
        columns_df.to_excel(
            writer, sheet_name="Column Details", index=False
        )
        errors_df.to_excel(
            writer, sheet_name="Errors", index=False
        )

    print("\n" + "=" * 50)
    print("DATA PROFILING COMPLETED")
    print("=" * 50)
    print(f"Files processed: {len(file_records)}")
    print(f"Columns profiled: {len(column_records)}")
    print(f"Errors: {len(error_records)}")
    print(f"Report saved at: {report_path}")


if __name__ == "__main__":
    main()
