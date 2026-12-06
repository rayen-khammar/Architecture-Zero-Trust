# Demarrer / arreter / voir l'etat du labo etat A (OPNsense + 5 VM clientes).
# Usage :  powershell -File C:\P2-etatA\scripts\vms\lab.ps1 start|stop|status
param([ValidateSet('start','stop','status')][string]$Action = 'status')
$vb  = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$fw  = 'OPNsense'
$vms = 'etatA-srv-bdd','etatA-srv-web','etatA-client-externe','etatA-attaquant','etatA-pc-employe2'

function Get-State($name) {
    ((& $vb showvminfo $name --machinereadable) | Where-Object { $_ -like 'VMState=*' }) -replace 'VMState=|"',''
}

switch ($Action) {
    'start' {
        foreach ($n in @($fw) + $vms) {
            if ((Get-State $n) -ne 'running') { & $vb startvm $n --type headless | Out-Null; "$n : demarree" }
            else { "$n : deja en marche" }
        }
        "Attendre ~1 min que tout soit pret. Console : VirtualBox > clic droit > Afficher (lab / Lab-EtatA-2026)."
    }
    'stop' {
        foreach ($n in $vms) {
            if ((Get-State $n) -eq 'running') { & $vb controlvm $n acpipowerbutton; "$n : arret demande" }
        }
        "OPNsense reste allume (l'arreter depuis sa GUI ou : VBoxManage controlvm OPNsense acpipowerbutton)."
    }
    'status' {
        foreach ($n in @($fw) + $vms) { '{0,-22} {1}' -f $n, (Get-State $n) }
    }
}
