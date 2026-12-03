# Carrega no botão principal da app Surfshark por UI Automation (a Surfshark não tem CLI no Windows).
# Uso: surfshark.ps1 connect|disconnect|state  → escreve o nome do botão antes/depois, ou ERRO: ...
param([ValidateSet('connect', 'disconnect', 'state')][string]$Action = 'state')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$AE = [System.Windows.Automation.AutomationElement]

function Find-Button {
    $p = Get-Process Surfshark -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $p -or $p.MainWindowHandle -eq 0) {
        # Abrir o .exe mostra a janela (ou arranca a app, se estiver fechada).
        Start-Process "$env:ProgramFiles\Surfshark\Surfshark.exe"
    }
    for ($i = 0; $i -lt 60; $i++) {
        $p = Get-Process Surfshark -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($p -and $p.MainWindowHandle -ne 0) {
            $win = $AE::FromHandle($p.MainWindowHandle)
            $cond = New-Object System.Windows.Automation.PropertyCondition($AE::AutomationIdProperty, 'connect_button')
            $btn = $win.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
            if ($btn) { return @($win, $btn) }
        }
        Start-Sleep -Milliseconds 500
    }
    throw 'Não encontrei o botão de ligar na app Surfshark (sessão terminada ou app mudou?).'
}

try {
    $win, $btn = Find-Button
    $name = $btn.Current.Name
    # O botão diz "Quick-connect" (desligada), "Cancel" (a ligar) ou "Disconnect" (ligada).
    $on = $name -match 'disconnect|cancel'
    $windowPattern = $win.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern)
    if (($Action -eq 'connect' -and -not $on) -or ($Action -eq 'disconnect' -and $on)) {
        # Com a janela minimizada o clique às vezes perde-se: restaurar, carregar e confirmar que o botão mudou.
        for ($try = 0; $try -lt 3 -and $btn.Current.Name -eq $name; $try++) {
            $windowPattern.SetWindowVisualState('Normal')
            Start-Sleep -Milliseconds 300
            $btn.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
            for ($i = 0; $i -lt 10 -and $btn.Current.Name -eq $name; $i++) {
                Start-Sleep -Milliseconds 300
                # Ao desligar, a Surfshark pode perguntar "Pause VPN temporarily?" (Pause / Disconnect): escolher Disconnect.
                $dialog = $win.FindFirst([System.Windows.Automation.TreeScope]::Descendants,
                    (New-Object System.Windows.Automation.PropertyCondition($AE::AutomationIdProperty, 'genericDialog_secondaryAction_button')))
                if ($dialog -and $dialog.Current.Name -match 'disconnect') {
                    $dialog.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
                }
            }
        }
        if ($btn.Current.Name -eq $name) { throw "Carreguei em '$name' mas a Surfshark não reagiu." }
    }
    if ($Action -ne 'state') {  # devolve a janela à bandeja/minimizada, como estava
        $windowPattern.SetWindowVisualState('Minimized')
    }
    "$name -> $($btn.Current.Name)"
} catch {
    "ERRO: $($_.Exception.Message)"
    exit 1
}
