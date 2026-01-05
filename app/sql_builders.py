def build_sector_comparison_sql() -> str:
    return """
WITH LatestScores AS (
    SELECT
        UserId,
        FinalScore,
        ROW_NUMBER() OVER (
            PARTITION BY UserId
            ORDER BY ScanExecutionDate DESC
        ) AS rn
    FROM tblExternalScanResult
)
SELECT
    u.Id AS UserId,
    s.Sector AS SectorName,
    ls.FinalScore AS UserScore,
    AVG(ls2.FinalScore) AS SectorAverageScore
FROM tblFM_UserDetails u
JOIN tblFM_Sector s
    ON u.SectorId = s.Id
JOIN LatestScores ls
    ON ls.UserId = u.Id AND ls.rn = 1
JOIN tblFM_UserDetails u2
    ON u2.SectorId = u.SectorId
JOIN LatestScores ls2
    ON ls2.UserId = u2.Id AND ls2.rn = 1
WHERE
    u.Id = ?
GROUP BY
    u.Id,
    s.Sector,
    ls.FinalScore
"""
