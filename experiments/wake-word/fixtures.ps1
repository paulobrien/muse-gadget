# Windows PowerShell, local synthetic speech only. Run from the repository root.
$ErrorActionPreference='Stop'
$dest=(New-Item -ItemType Directory -Force -Path '.local/wake-lab').FullName
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$engine=[Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]::new()
$resultType=[Windows.Media.SpeechSynthesis.SpeechSynthesisStream,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$convert=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.IsGenericMethod -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name.StartsWith('IAsyncOperation' ) } | Select-Object -First 1)
$method=$convert.MakeGenericMethod($resultType)
$phrases=@('Hey Molly','Hey Polly','Hey Marley','Hey Mummy','Hey Ollie','Hey Holly','Hey Muse','Hey Molly, can you help me?', 'Hey Molly, what is the time?', 'Okay, Molly', 'Hey Dolly','Hey Wally','Hey Millie','Hey money','Hi Molly','Hello Molly','Molly','What time is it?', 'I went to the shops this morning to get some milk.', 'It might be sunny tomorrow, please bring a hat.', 'The meeting is scheduled for tomorrow at nine.', 'Play music.', 'Turn the lights on please.', 'Hey, how are you doing?', 'Maybe we can go for a walk after dinner.', 'I have a question about the new display.')
try {
 foreach ($voice in [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]::AllVoices) {
  if ($voice.DisplayName -notin 'Microsoft George','Microsoft Hazel','Microsoft Susan') {continue}
  $engine.Voice=$voice
  $name=$voice.DisplayName.Split(' ')[1]
  foreach($rate in 85,100,115,92,108) {
   $engine.Options.SpeakingRate=$rate/100.0
   $count=if ($rate -in 85,115) {1} elseif ($rate -eq 100) {7} else {$phrases.Count}
   for ($i=0;$i -lt $count;$i++){
    $task=$method.Invoke($null,@($engine.SynthesizeTextToStreamAsync($phrases[$i])))
    $audio=$task.GetAwaiter().GetResult()
    $inputStream=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($audio)
    $file=[IO.File]::Create((Join-Path $dest "$name-$rate-$i.wav"))
    try {$inputStream.CopyTo($file)} finally {$file.Dispose(); $inputStream.Dispose(); $audio.Dispose()}
   }
  }
  Write-Output "Generated $name"
 }
} finally {$engine.Dispose()}
