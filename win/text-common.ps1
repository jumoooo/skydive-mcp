function ConvertTo-SkydiveComparableText([string]$Text) {
    # WinUI/RichEdit may expose LF, CRLF or CR for the same line boundary.
    # Preserve all other characters, case, whitespace and blank lines exactly.
    return $Text.Replace("`r`n", "`n").Replace("`r", "`n")
}
function Test-SkydiveDraft([string]$Actual, [string]$Expected) {
    return [string]::Equals((ConvertTo-SkydiveComparableText $Actual), (ConvertTo-SkydiveComparableText $Expected), [StringComparison]::Ordinal)
}
