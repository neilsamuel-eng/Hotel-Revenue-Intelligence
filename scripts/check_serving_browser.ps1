
$ErrorActionPreference='Continue'
$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path (Resolve-Path '.').Path 'data/local/playwright'
$env:HOTEL_TEST_BROWSER_URL='https://localhost:8443'
Remove-Item Env:NO_COLOR -ErrorAction SilentlyContinue
$compose=@('-f','compose.serving.yaml','--env-file','data/local/serving.env')
$python=@(
    'import asyncio',
    'from datetime import datetime, timedelta, timezone',
    'from hotel_studio.mcp_servers import pool, services',
    'async def issue():',
    '    async with pool() as database:',
    '        store = services(database).store',
    '        for hotel in ("city", "city"):',
    '            print(await store.invite(hotel, True, datetime.now(timezone.utc) + timedelta(minutes=12)))',
    'asyncio.run(issue())'
) -join [char]10
$invites=@($python | docker compose @compose exec -T advisor-api python - 2>$null)
if ($LASTEXITCODE -ne 0 -or $invites.Count -ne 2) { throw 'Local browser invite generation failed.' }
try {
    $env:HOTEL_BROWSER_OWNER=$invites[0]
    $env:HOTEL_BROWSER_OTHER=$invites[1]
    npm --prefix ui run test -- live
    $result=$LASTEXITCODE
} finally {
    Remove-Item Env:HOTEL_BROWSER_OWNER,Env:HOTEL_BROWSER_OTHER -ErrorAction SilentlyContinue
    Remove-Variable invites -ErrorAction SilentlyContinue
}
exit $result
