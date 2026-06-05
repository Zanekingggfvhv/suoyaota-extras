"""
CFFEX 持仓表格 OCR 识别 + 分析一体化工具
===========================================
用法:
  python ocr_cffex.py <截图文件>
  python ocr_cffex.py screenshot.png

依赖(可选, 用于OCR):
  pip install pytesseract pillow
  
  还需安装 Tesseract OCR:
  https://github.com/UB-Mannheim/tesseract/wiki
  下载安装时勾选中文简体语言包

如果OCR不可用，可以直接粘贴数据到分析引擎:
  python cffex_analysis.py "上证50 +空811手 加仓 +多230手 减仓 ..."
"""
import sys, os, re, subprocess
from pathlib import Path

# ═══════════════════════════════════════════
# 配置
# ═══════════════════════════════════════════
TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
    os.path.expanduser(r"~\.reasonix\tesseract\tesseract.exe"),
]

INDEX_PATTERNS = {
    "IH": re.compile(r"(上证\s*50|IH)", re.IGNORECASE),
    "IF": re.compile(r"(沪深\s*300|IF)", re.IGNORECASE),
    "IC": re.compile(r"(中证\s*500|IC)", re.IGNORECASE),
    "IM": re.compile(r"(中证\s*1000|IM)", re.IGNORECASE),
}
INDEX_NAMES = {"IH": "上证50", "IF": "沪深300", "IC": "中证500", "IM": "中证1000"}


# ═══════════════════════════════════════════
# 查找 tesseract
# ═══════════════════════════════════════════
def find_tesseract():
    """查找系统上的 tesseract"""
    import shutil
    sys_tess = shutil.which("tesseract")
    if sys_tess:
        return sys_tess
    for p in TESSERACT_PATHS:
        if os.path.exists(p):
            return p
    return None


# ═══════════════════════════════════════════
# OCR 识别
# ═══════════════════════════════════════════
def ocr_with_tesseract(image_path: str) -> str:
    """使用 tesseract 进行 OCR"""
    tess_path = find_tesseract()
    if not tess_path:
        return ""
    
    try:
        import pytesseract
        from PIL import Image, ImageEnhance
    except ImportError:
        return ""
    
    pytesseract.pytesseract.tesseract_cmd = tess_path
    
    img = Image.open(image_path)
    # 预处理
    img = img.convert("L")
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(1.8)
    img = img.point(lambda x: 0 if x < 140 else 255, "1")
    
    w, h = img.size
    if w < 800:
        img = img.resize((w*2, h*2), Image.LANCZOS)
    
    try:
        return pytesseract.image_to_string(img, lang="chi_sim+eng", config="--psm 6")
    except:
        try:
            return pytesseract.image_to_string(img, lang="eng", config="--psm 6")
        except:
            return ""


def ocr_with_windows_api(image_path: str) -> str:
    """使用 Windows 内置 OCR (备用方案, 可能不稳定)"""
    ps_script = rf'''
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime] | Out-Null

$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $engine) {{ exit 1 }}

try {{
    $file = [Windows.Storage.StorageFile]::GetFileFromPathAsync("{os.path.abspath(image_path)}").AsTask().Result
    $stream = $file.OpenReadAsync().AsTask().Result
    $decoder = [Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream).AsTask().Result
    $bitmap = $decoder.GetSoftwareBitmapAsync().AsTask().Result
    $result = $engine.RecognizeAsync($bitmap).AsTask().Result
    foreach ($line in $result.Lines) {{
        $text = ($line.Words | % {{ $_.Text }}) -join ""
        Write-Output $text
    }}
}} catch {{
    Write-Output "ERROR: $_"
}}
'''
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace"
        )
        return (result.stdout or "").strip()
    except:
        return ""


# ═══════════════════════════════════════════
# 解析 OCR 输出
# ═══════════════════════════════════════════
def parse_ocr_text(text: str) -> dict:
    """从 OCR 文本中提取表格数据"""
    result = {}
    for code, pat in INDEX_PATTERNS.items():
        for line in text.split("\n"):
            m = pat.search(line)
            if not m:
                continue
            # 找净多空: +空811手, +多22手
            nets = re.findall(r'([+-])\s*([多空])\s*(\d+)\s*手?', line)
            ops = re.findall(r'(加仓|减仓)', line)
            if len(nets) >= 2:
                result[code] = {
                    "name": INDEX_NAMES[code],
                    "all_net": f"{nets[0][0]}{nets[0][1]}{nets[0][2]}手",
                    "all_op": ops[0] if ops else "?",
                    "citic_net": f"{nets[1][0]}{nets[1][1]}{nets[1][2]}手",
                    "citic_op": ops[1] if len(ops) > 1 else "?",
                }
            break
    return result


# ═══════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("CFFEX 持仓截图 OCR 识别 + 分析工具")
        print()
        print("用法: python ocr_cffex.py <截图文件>")
        print()
        print("前提条件 (二选一):")
        print("  A. 安装 Tesseract OCR (推荐)")
        print("     下载: https://github.com/UB-Mannheim/tesseract/wiki")
        print("     安装时勾选 Chinese Simplified 语言包")
        print("     pip install pytesseract pillow")
        print()
        print("  B. 无需安装 (使用 Windows 内置 OCR)")
        print("     Win10/Win11 自带，但稳定性稍差")
        print()
        print("如果 OCR 不可用，请手动粘贴数据:")
        print("  python cffex_analysis.py")
        sys.exit(0)
    
    image_path = sys.argv[1]
    if not os.path.exists(image_path):
        print(f"❌ 文件不存在: {image_path}")
        sys.exit(1)
    
    print(f"📷 识别: {os.path.basename(image_path)}")
    
    # 尝试 OCR
    ocr_text = ""
    method = ""
    
    # 优先 tesseract
    ocr_text = ocr_with_tesseract(image_path)
    if ocr_text:
        method = "Tesseract OCR"
    else:
        # 备用 Windows OCR
        print("   Tesseract 不可用, 尝试 Windows 内置 OCR...")
        ocr_text = ocr_with_windows_api(image_path)
        if ocr_text and "ERROR" not in ocr_text:
            method = "Windows 内置 OCR"
    
    if not ocr_text or "ERROR" in ocr_text:
        print(f"❌ OCR 识别失败")
        print()
        print(f"💡 手动方案:")
        print(f"   1. 安装 Tesseract OCR:")
        print(f"      https://github.com/UB-Mannheim/tesseract/wiki")
        print(f"   2. 或直接粘贴数据运行分析:")
        print(f"      python cffex_analysis.py")
        sys.exit(1)
    
    print(f"   ✅ OCR 成功 (使用 {method})")
    print(f"\n--- OCR 输出 ---")
    for line in ocr_text.split("\n")[:20]:
        print(f"  {line}")
    print(f"--- 结束 ---")
    
    data = parse_ocr_text(ocr_text)
    
    if not data:
        print(f"\n⚠️ 未能自动解析表格，请检查 OCR 输出")
        print(f"   可手动整理后运行: python cffex_analysis.py")
        sys.exit(1)
    
    print(f"\n✅ 解析成功: {len(data)} 个合约")
    for code in ["IH", "IF", "IC", "IM"]:
        if code in data:
            d = data[code]
            print(f"  {d['name']}: {d['all_net']} {d['all_op']} | {d['citic_net']} {d['citic_op']}")
    
    # 运行分析
    print(f"\n{'='*60}")
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from cffex_analysis import analyze
        print(analyze(data))
    except ImportError:
        print("(cffex_analysis.py 未找到)")
