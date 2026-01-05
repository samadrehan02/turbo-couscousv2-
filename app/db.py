from pathlib import Path

SQLITE_DB_PATH = Path(__file__).parent.parent / "temp.db"

SCHEMA_TEXT = """
tblExternalScanResult(
  Id,
  UserId,
  FinalScore,
  ScanExecutionDate
)

tblFM_UserDetails(
  Id,
  SectorId,
  TotalEmployees
)

tblFM_Sector(
  Id,
  Sector
)
"""