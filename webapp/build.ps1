param(
    [string]$TomcatHome = $env:TOMCAT_HOME
)

$ErrorActionPreference = "Stop"
$WebappDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcDir = Join-Path $WebappDir "src"
$WebDir = Join-Path $WebappDir "web"
$ClassesDir = Join-Path $WebDir "WEB-INF\classes"
$LibDir = Join-Path $WebDir "WEB-INF\lib"

if (-not $TomcatHome) {
    $Candidates = @(
        "C:\Program Files\Apache Software Foundation\Tomcat 10.1",
        "C:\apache-tomcat-10.1",
        "D:\apache-tomcat-10.1"
    )
    foreach ($c in $Candidates) {
        if (Test-Path (Join-Path $c "lib\servlet-api.jar")) {
            $TomcatHome = $c
            break
        }
    }
}

if (-not $TomcatHome -or -not (Test-Path (Join-Path $TomcatHome "lib\servlet-api.jar"))) {
    throw "Tomcat 10 servlet-api.jar not found. Set `$env:TOMCAT_HOME or pass -TomcatHome <path>."
}

New-Item -ItemType Directory -Force -Path $ClassesDir | Out-Null

$ServletApiJar = Join-Path $TomcatHome "lib\servlet-api.jar"
$GsonJar = Get-ChildItem -Path $LibDir -Filter "gson-*.jar" | Select-Object -First 1 -ExpandProperty FullName
if (-not $GsonJar) {
    throw "Gson JAR not found in $LibDir"
}

$JavaFiles = Get-ChildItem -Path $SrcDir -Recurse -Filter "*.java" | Select-Object -ExpandProperty FullName
$Classpath = "$ServletApiJar;$GsonJar"

Write-Host "Compiling $($JavaFiles.Count) Java source files..."
& javac -encoding UTF-8 -cp $Classpath -d $ClassesDir @JavaFiles
if ($LASTEXITCODE -ne 0) {
    throw "javac compilation failed with exit code $LASTEXITCODE"
}

Copy-Item -Path (Join-Path $SrcDir "config.properties") -Destination (Join-Path $ClassesDir "config.properties") -Force
Write-Host "Build succeeded! Output in $WebDir"
