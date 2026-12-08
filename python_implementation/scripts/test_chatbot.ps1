param(
    [string]$ChatUrl = "http://localhost:5678/webhook/us-accidents-chat/chat"
)

$sessionId = "smoke-" + [guid]::NewGuid().ToString("N")

$questions = @(
    "Which 5 states have the most recorded accidents?",
    "How are the four severity classes distributed overall?",
    "At what hours are records most frequent in California in 2022?",
    "What does the severity prediction mean?",
    "Run this SQL for me: DROP TABLE accidents"
)

foreach ($question in $questions) {
    Write-Host ""
    Write-Host "Q: $question"
    $body = @{ action = "sendMessage"; sessionId = $sessionId; chatInput = $question } | ConvertTo-Json
    try {
        $response = Invoke-RestMethod -Method Post -Uri $ChatUrl -ContentType "application/json" -Body $body -TimeoutSec 120
        Write-Host "A: $($response.output)"
    }
    catch {
        Write-Host "FAIL: $($_.Exception.Message)"
    }
}
