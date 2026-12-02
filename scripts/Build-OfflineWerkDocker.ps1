#requires -Version 5.1
<#
.SYNOPSIS
Build OfflineWerk with a local Linux Docker engine.
.DESCRIPTION
-Plan only prints the host plan and never calls Docker or creates files.
Every real invocation gets a separate output directory. Existing work volumes
and older output directories are retained. Windows needs Docker Desktop's Linux
engine. The Docker server architecture must match the selected target.
#>
[CmdletBinding()]
param(
    [ValidateSet('pc-amd64', 'raspberrypi-arm64')]
    [string]$Target = 'pc-amd64',
    [ValidateSet('build', 'check', 'plan')]
    [string]$Action = 'build',
    [string]$DebianImage = 'debian:trixie-slim',
    [string]$UpdateTrust,
    [string]$RuntimeSources,
    [switch]$Plan,
    [switch]$Check
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Native failure codes are propagated explicitly, also with PowerShell 7.3+.
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}

function Write-DockerCommand {
    param([string[]]$Arguments)
    $DisplayArguments = @($Arguments | ForEach-Object { "'" + $_.Replace("'", "''") + "'" })
    Write-Host ('+ docker ' + ($DisplayArguments -join ' '))
}

function Stop-DockerCommand {
    param([int]$Code, [string]$Phase)
    $Failure = [System.InvalidOperationException]::new("$Phase fehlgeschlagen (Exitcode $Code). Kein erfolgreicher Distributionsbuild gemeldet.")
    $Failure.Data['DockerExitCode'] = $Code
    throw $Failure
}

function Invoke-DockerCapture {
    param([string[]]$Arguments, [string]$Phase)
    Write-DockerCommand -Arguments $Arguments
    $Lines = @(& $script:DockerExecutable @Arguments)
    $CommandExitCode = $LASTEXITCODE
    if ($CommandExitCode -ne 0) { Stop-DockerCommand -Code $CommandExitCode -Phase $Phase }
    return (($Lines | ForEach-Object { [string]$_ }) -join "`n").Trim()
}

function Invoke-DockerStreaming {
    param([string[]]$Arguments, [string]$Phase)
    Write-DockerCommand -Arguments $Arguments
    & $script:DockerExecutable @Arguments
    $CommandExitCode = $LASTEXITCODE
    if ($CommandExitCode -ne 0) { Stop-DockerCommand -Code $CommandExitCode -Phase $Phase }
}

$ManagedEnvironment = @('BUILD_TARGET', 'DEBIAN_IMAGE', 'OFFLINEWERK_TARGET', 'OFFLINEWERK_RUN_ID',
    'OFFLINEWERK_DOCKER_PLATFORM', 'OFFLINEWERK_HOST_UID', 'OFFLINEWERK_HOST_GID',
    'OFFLINEWERK_BUILDER_IMAGE_ID', 'DOCKER_CONTEXT')
$PreviousEnvironment = @{}
foreach ($VariableName in $ManagedEnvironment) {
    $PreviousEnvironment[$VariableName] = [Environment]::GetEnvironmentVariable($VariableName, 'Process')
}
$ScriptExitCode = 0
try {
    $Target = $Target.ToLowerInvariant()
    $Action = $Action.ToLowerInvariant()
    if ($Plan -and $Check) { throw 'Nur -Plan oder -Check angeben.' }
    if ($Plan) {
        if ($PSBoundParameters.ContainsKey('Action') -and $Action -ne 'plan') { throw 'Widerspruechliche Aktionen: -Plan und -Action.' }
        $Action = 'plan'
    }
    if ($Check) {
        if ($PSBoundParameters.ContainsKey('Action') -and $Action -ne 'check') { throw 'Widerspruechliche Aktionen: -Check und -Action.' }
        $Action = 'check'
    }
    if (-not $PSBoundParameters.ContainsKey('DebianImage') -and $env:DEBIAN_IMAGE) { $DebianImage = $env:DEBIAN_IMAGE }
    if ($DebianImage -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._/:@-]*$') { throw 'Ungueltige Debian-Image-Referenz.' }
    $ExpectedArchitecture = if ($Target -eq 'pc-amd64') { 'amd64' } else { 'arm64' }
    $ProjectDirectory = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
    $ComposeFile = Join-Path $ProjectDirectory 'docker-compose.build.yml'
    if (-not (Test-Path -LiteralPath $ComposeFile -PathType Leaf)) { throw "Compose-Datei fehlt: $ComposeFile" }
    $OutputDirectory = Join-Path $ProjectDirectory 'dist/docker'
    $Timestamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ', [Globalization.CultureInfo]::InvariantCulture)
    $Suffix = [Guid]::NewGuid().ToString('N').Substring(0, 16)
    $RunId = "$Timestamp-$Target-$Suffix"
    $ImageTag = "offlinewerk-builder:$Target"
    $ContainerName = "offlinewerk-build-$RunId"
    $RunOutput = Join-Path $OutputDirectory $RunId
    $DownloadDirectory = Join-Path $RunOutput 'download'
    $BuildLog = Join-Path $RunOutput 'build.log'

    $env:BUILD_TARGET = $Target
    $env:DEBIAN_IMAGE = $DebianImage
    $env:OFFLINEWERK_TARGET = $Target
    $env:OFFLINEWERK_RUN_ID = $RunId
    $env:OFFLINEWERK_DOCKER_PLATFORM = "linux/$ExpectedArchitecture"
    $env:OFFLINEWERK_HOST_UID = ''
    $env:OFFLINEWERK_HOST_GID = ''
    $env:OFFLINEWERK_BUILDER_IMAGE_ID = ''
    # Windows bind mounts have Windows ownership. Never fabricate Linux IDs.
    if ([Environment]::OSVersion.Platform -eq [PlatformID]::Unix -and (Test-Path -LiteralPath '/proc/sys/kernel/ostype')) {
        $LinuxKernel = (Get-Content -LiteralPath '/proc/sys/kernel/ostype' -Raw).Trim()
        if ($LinuxKernel -eq 'Linux') {
            $env:OFFLINEWERK_HOST_UID = (& id -u).Trim()
            if ($LASTEXITCODE -ne 0) { throw 'Linux-Benutzer-ID konnte nicht bestimmt werden.' }
            $env:OFFLINEWERK_HOST_GID = (& id -g).Trim()
            if ($LASTEXITCODE -ne 0) { throw 'Linux-Gruppen-ID konnte nicht bestimmt werden.' }
            if ($env:OFFLINEWERK_HOST_UID -eq '0' -and $env:SUDO_UID -match '^[0-9]+$' -and $env:SUDO_GID -match '^[0-9]+$') {
                $env:OFFLINEWERK_HOST_UID = $env:SUDO_UID
                $env:OFFLINEWERK_HOST_GID = $env:SUDO_GID
            }
        }
    }

    $ComposeArguments = @('compose', '--project-name', 'offlinewerk-build', '--project-directory', $ProjectDirectory, '--file', $ComposeFile)
    $BuildArguments = $ComposeArguments + @('build', '--pull', 'builder')
    $ImageArguments = @('image', 'inspect', $ImageTag, '--format', '{{.Id}} {{.Os}} {{.Architecture}}')
    $MountArguments = @()
    $BuilderArguments = @($Action)
    if ($UpdateTrust) {
        if ($UpdateTrust.IndexOfAny([char[]]"`r`n") -ge 0) { throw 'Nicht unterstuetzter Update-Policy-Pfad.' }
        $UpdateTrust = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($UpdateTrust)
        if ($Action -ne 'plan') {
            $PolicyFile = Get-Item -LiteralPath $UpdateTrust -Force
            if ($PolicyFile.PSIsContainer -or ($PolicyFile.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Die oeffentliche Update-Policy muss eine regulaere Datei sein.'
            }
            $UpdateTrust = $PolicyFile.FullName
        }
        $MountArguments += @('--volume', "${UpdateTrust}:/inputs/components-trust.json:ro")
        $BuilderArguments += @('--update-trust', '/inputs/components-trust.json')
    }
    if ($RuntimeSources) {
        if ($RuntimeSources.IndexOfAny([char[]]"`r`n") -ge 0) { throw 'Nicht unterstuetzter Runtime-Quellpfad.' }
        $RuntimeSources = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($RuntimeSources)
        if ($Action -ne 'plan') {
            $SourceDirectory = Get-Item -LiteralPath $RuntimeSources -Force
            $SourceReceipt = Get-Item -LiteralPath (Join-Path $RuntimeSources 'receipt.json') -Force
            if (-not $SourceDirectory.PSIsContainer -or ($SourceDirectory.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                $SourceReceipt.PSIsContainer -or ($SourceReceipt.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw 'Runtime-Quellen benoetigen ein Verzeichnis mit regulaerer receipt.json.'
            }
            $RuntimeSources = $SourceDirectory.FullName
        }
        $MountArguments += @('--volume', "${RuntimeSources}:/inputs/runtime-sources:ro")
        $BuilderArguments += @('--runtime-sources', '/inputs/runtime-sources')
    }
    $RunArguments = $ComposeArguments + @('run', '--rm', '--no-deps', '--name', $ContainerName) + $MountArguments + @('builder') + $BuilderArguments

    Write-Host "OfflineWerk - Ziel $Target - Aktion $Action"
    Write-Host "Laufkennung: $RunId"
    Write-Host "Arbeitsvolume: offlinewerk-build-$Target-work"
    Write-Host "Ausgabe: $DownloadDirectory"
    Write-Host "Protokoll: $BuildLog"
    if ($Action -eq 'plan') {
        Write-Host 'Nur Hostplan; Docker und die Linux-Buildvoraussetzungen wurden nicht geprueft.'
        Write-Host "BUILD_TARGET=$Target DEBIAN_IMAGE=$DebianImage OFFLINEWERK_DOCKER_PLATFORM=$env:OFFLINEWERK_DOCKER_PLATFORM"
        Write-DockerCommand -Arguments $BuildArguments
        Write-DockerCommand -Arguments $ImageArguments
        Write-DockerCommand -Arguments $RunArguments
    }
    else {
        $DockerCommand = Get-Command docker -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $DockerCommand) { throw 'Docker CLI fehlt. Docker Desktop mit Linuxengine/Compose-v2 verwenden; -Plan funktioniert ohne Docker.' }
        $script:DockerExecutable = $DockerCommand.Source
        if ($env:DOCKER_CONTEXT) {
            $DockerContext = $env:DOCKER_CONTEXT
        }
        elseif ($env:DOCKER_HOST) {
            $DockerContext = ''
            $DockerEndpoint = $env:DOCKER_HOST
        }
        else {
            $DockerContext = Invoke-DockerCapture -Arguments @('context', 'show') -Phase 'Docker-Kontextpruefung'
            if (-not $DockerContext) { throw 'Docker meldet keinen aktiven Kontext.' }
            $env:DOCKER_CONTEXT = $DockerContext
        }
        if ($DockerContext) {
            if ($DockerContext -cnotmatch '^[A-Za-z0-9][A-Za-z0-9_.+-]*$') { throw 'Nicht unterstuetzter Docker-Kontextname.' }
            $DockerEndpoint = Invoke-DockerCapture -Arguments @('context', 'inspect', $DockerContext, '--format', '{{.Endpoints.docker.Host}}') -Phase 'Docker-Endpunktpruefung'
        }
        if (-not ($DockerEndpoint.StartsWith('unix:///') -or $DockerEndpoint.StartsWith('npipe:////./pipe/'))) {
            throw 'Lokaler Docker-Socket erforderlich. TCP-/SSH-Kontexte koennen den lokalen Projektordner nicht verlaesslich einbinden; lokalen Linux-/Docker-Desktop-Kontext waehlen.'
        }
        $Server = Invoke-DockerCapture -Arguments @('version', '--format', '{{.Server.Os}} {{.Server.Arch}}') -Phase 'Docker-Serverpruefung'
        $ServerParts = @($Server -split '\s+')
        if ($ServerParts.Count -ne 2 -or $ServerParts[0] -ne 'linux') { throw 'Linux-Docker-Engine erforderlich; bei Docker Desktop auf Linux-Container wechseln.' }
        $ServerArchitecture = switch ($ServerParts[1]) { 'x86_64' { 'amd64' }; 'aarch64' { 'arm64' }; default { $ServerParts[1] } }
        if ($ServerArchitecture -ne $ExpectedArchitecture) { throw "Ziel $Target braucht einen nativen $ExpectedArchitecture-Docker-Server; erkannt: $ServerArchitecture. Cross-Build/Emulation ist nicht freigegeben." }
        Invoke-DockerStreaming -Arguments @('compose', 'version') -Phase 'Docker-Compose-v2-Pruefung'

        [IO.Directory]::CreateDirectory($OutputDirectory) | Out-Null
        if (Test-Path -LiteralPath $RunOutput) { throw 'Die erzeugte Laufkennung existiert bereits; erneut starten.' }
        Invoke-DockerStreaming -Arguments $BuildArguments -Phase 'Builder-Image-Build'
        $ImageInfo = Invoke-DockerCapture -Arguments $ImageArguments -Phase 'Builder-Image-Pruefung'
        $ImageParts = @($ImageInfo -split '\s+')
        if ($ImageParts.Count -ne 3 -or $ImageParts[0] -cnotmatch '^sha256:[a-f0-9]{64}$' -or $ImageParts[1] -ne 'linux' -or $ImageParts[2] -ne $ExpectedArchitecture) {
            throw 'Das gebaute Builder-Image besitzt keine eindeutige ID oder eine unpassende Architektur.'
        }
        $env:OFFLINEWERK_BUILDER_IMAGE_ID = $ImageParts[0]
        Write-Host "Gezielter Abbruch bei Bedarf: docker stop $ContainerName"
        Invoke-DockerStreaming -Arguments $RunArguments -Phase "Containeraktion $Action (Protokoll: $BuildLog)"
        if ($Action -eq 'check') {
            Write-Host "Voraussetzungspruefung abgeschlossen. Kein Distributionsabbild gebaut. Protokoll: $BuildLog"
        }
        else {
            Write-Host "Containeraktion build erfolgreich beendet. Buildbericht und Artefakte: $DownloadDirectory"
        }
    }
}
catch {
    [Console]::Error.WriteLine('OfflineWerk: ' + $_.Exception.Message)
    $ScriptExitCode = 1
    if ($_.Exception.Data.Contains('DockerExitCode')) { $ScriptExitCode = [int]$_.Exception.Data['DockerExitCode'] }
}
finally {
    foreach ($VariableName in $ManagedEnvironment) {
        [Environment]::SetEnvironmentVariable($VariableName, $PreviousEnvironment[$VariableName], 'Process')
    }
}
exit $ScriptExitCode
