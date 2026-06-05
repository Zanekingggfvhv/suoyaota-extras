
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]

$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) { Write-Output 'ENGINE_FAILED'; exit 1 }

try {
    $task = [Windows.Storage.StorageFile]::GetFileFromPathAsync('C:\Users\zwang\AppData\Local\Temp\reasonix-pasted-images\enlarged.png')
    $task.Wait()
    $file = $task.Result
    
    $streamTask = $file.OpenReadAsync()
    $streamTask.Wait()
    $stream = $streamTask.Result
    
    $decoderTask = [Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)
    $decoderTask.Wait()
    $decoder = $decoderTask.Result
    
    $bitmapTask = $decoder.GetSoftwareBitmapAsync()
    $bitmapTask.Wait()
    $bitmap = $bitmapTask.Result
    
    $resultTask = $engine.RecognizeAsync($bitmap)
    $resultTask.Wait()
    $result = $resultTask.Result
    
    foreach ($line in $result.Lines) {
        $text = ($line.Words | ForEach-Object { $_.Text }) -join ' '
        Write-Output $text
    }
} catch {
    Write-Output "ERROR: $_"
}
