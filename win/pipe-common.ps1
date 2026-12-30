function Read-Packet($stream, [int]$limit = 12582912) {
    $header = New-Object byte[] 4
    Read-Exactly $stream $header
    $length = [BitConverter]::ToInt32($header, 0)
    if ($length -lt 1 -or $length -gt $limit) { throw 'Invalid pipe packet size.' }
    $body = New-Object byte[] $length
    Read-Exactly $stream $body
    return [Text.Encoding]::UTF8.GetString($body)
}
function Read-Exactly($stream, [byte[]]$buffer) {
    $offset = 0
    while ($offset -lt $buffer.Length) {
        $task = $stream.ReadAsync($buffer, $offset, $buffer.Length - $offset)
        if (-not $task.Wait(20000)) { throw 'Pipe read timed out.' }
        $count = $task.Result
        if ($count -eq 0) { throw 'Pipe disconnected before packet completed.' }
        $offset += $count
    }
}
function Write-Packet($stream, [string]$text) {
    $body = [Text.Encoding]::UTF8.GetBytes($text)
    if ($body.Length -gt 12582912) { throw 'Response too large.' }
    $header = [BitConverter]::GetBytes([int]$body.Length)
    $stream.Write($header,0,4)
    $stream.Write($body,0,$body.Length)
    $stream.Flush()
}
