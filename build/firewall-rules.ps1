# ===========================================================================
#  AI-Stack - Tailscale-scoped firewall rules (idempotent)
#  Deployed by the Inno Setup installer and run hidden (admin context).
#  NOTE: if you change DSH_PORT / HERMES_PORT in src/config.py, update the
#        port list here AND the #define ports in build/installer.iss.
# ===========================================================================
param(
    [switch]$Remove   # -Remove deletes our rules (used on uninstall)
)

$rules = @(
    @{ Name = 'AI-Stack DeepSeek Harness 3080 (Tailscale only)'; Port = 3080 },
    @{ Name = 'AI-Stack Hermes 8000 (Tailscale only)';           Port = 8000 }
)

foreach ($r in $rules) {
    $existing = Get-NetFirewallRule -DisplayName $r.Name -ErrorAction SilentlyContinue
    if ($Remove) {
        if ($existing) { $existing | Remove-NetFirewallRule }
    }
    elseif (-not $existing) {
        New-NetFirewallRule -DisplayName $r.Name `
            -Direction Inbound -Action Allow `
            -Protocol TCP -LocalPort $r.Port `
            -RemoteAddress 100.64.0.0/10 -Profile Any | Out-Null
    }
}
