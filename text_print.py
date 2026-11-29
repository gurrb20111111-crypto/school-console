"""글자를 윈도우 프린터로 바로 인쇄한다 (대화상자 없음, pywin32 없이 ctypes + GDI).

알림장 전달사항 출력용. 제목 한 줄 + 날짜/쪽 번호, 본문은 종이 폭에 맞춰 줄바꿈하고 넘치면 다음 쪽.
output=파일경로 를 주면 'Microsoft Print to PDF' 같은 프린터가 그 파일로 저장한다(시험용).
"""
import ctypes
import ctypes.wintypes as W

gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)

LOGPIXELSX, LOGPIXELSY = 88, 90
PHYSICALWIDTH, PHYSICALHEIGHT = 110, 111
PHYSICALOFFSETX, PHYSICALOFFSETY = 112, 113
FW_NORMAL, FW_BOLD = 400, 700
HANGUL_CHARSET = 129


class DOCINFOW(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_int), ("lpszDocName", W.LPCWSTR), ("lpszOutput", W.LPCWSTR),
                ("lpszDatatype", W.LPCWSTR), ("fwType", W.DWORD)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", W.LONG), ("cy", W.LONG)]


class PRINTER_INFO_4W(ctypes.Structure):
    _fields_ = [("pPrinterName", W.LPWSTR), ("pServerName", W.LPWSTR), ("Attributes", W.DWORD)]


gdi32.CreateDCW.restype = W.HDC
gdi32.CreateDCW.argtypes = [W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, ctypes.c_void_p]
gdi32.CreateFontW.restype = W.HFONT
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [W.DWORD] * 8 + [W.LPCWSTR]
gdi32.SelectObject.restype = W.HGDIOBJ
gdi32.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]
gdi32.DeleteObject.argtypes = [W.HGDIOBJ]
gdi32.DeleteDC.argtypes = [W.HDC]
gdi32.GetDeviceCaps.argtypes = [W.HDC, ctypes.c_int]
gdi32.StartDocW.argtypes = [W.HDC, ctypes.POINTER(DOCINFOW)]
gdi32.StartPage.argtypes = [W.HDC]
gdi32.EndPage.argtypes = [W.HDC]
gdi32.EndDoc.argtypes = [W.HDC]
gdi32.AbortDoc.argtypes = [W.HDC]
gdi32.TextOutW.argtypes = [W.HDC, ctypes.c_int, ctypes.c_int, W.LPCWSTR, ctypes.c_int]
gdi32.GetTextExtentPoint32W.argtypes = [W.HDC, W.LPCWSTR, ctypes.c_int, ctypes.POINTER(SIZE)]
gdi32.MoveToEx.argtypes = [W.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
gdi32.LineTo.argtypes = [W.HDC, ctypes.c_int, ctypes.c_int]
winspool.GetDefaultPrinterW.argtypes = [W.LPWSTR, ctypes.POINTER(W.DWORD)]
winspool.EnumPrintersW.argtypes = [W.DWORD, W.LPWSTR, W.DWORD, ctypes.c_void_p, W.DWORD,
                                   ctypes.POINTER(W.DWORD), ctypes.POINTER(W.DWORD)]


def default_printer():
    n = W.DWORD(0)
    winspool.GetDefaultPrinterW(None, ctypes.byref(n))
    if not n.value:
        return ""
    buf = ctypes.create_unicode_buffer(n.value)
    return buf.value if winspool.GetDefaultPrinterW(buf, ctypes.byref(n)) else ""


def list_printers():
    flags = 2 | 4                                   # LOCAL | CONNECTIONS
    need, cnt = W.DWORD(0), W.DWORD(0)
    winspool.EnumPrintersW(flags, None, 4, None, 0, ctypes.byref(need), ctypes.byref(cnt))
    if not need.value:
        return []
    buf = ctypes.create_string_buffer(need.value)
    if not winspool.EnumPrintersW(flags, None, 4, buf, need, ctypes.byref(need), ctypes.byref(cnt)):
        return []
    arr = ctypes.cast(buf, ctypes.POINTER(PRINTER_INFO_4W))
    return [arr[i].pPrinterName for i in range(cnt.value)]


def _font(hdc, pt, bold=False, face="맑은 고딕"):
    h = -int(round(pt * gdi32.GetDeviceCaps(hdc, LOGPIXELSY) / 72.0))
    return gdi32.CreateFontW(h, 0, 0, 0, FW_BOLD if bold else FW_NORMAL, 0, 0, 0, HANGUL_CHARSET,
                             0, 0, 0, 0, face)


def _width(hdc, s):
    sz = SIZE()
    gdi32.GetTextExtentPoint32W(hdc, s, len(s), ctypes.byref(sz))
    return sz.cx, sz.cy


def _wrap(hdc, line, maxw):
    """한 줄을 종이 폭에 맞게 자른다. 이어지는 줄은 앞 들여쓰기만큼 띄운다."""
    if not line:
        return [""]
    if _width(hdc, line)[0] <= maxw:
        return [line]
    indent = " " * (len(line) - len(line.lstrip(" ")) + 2)
    out, cur = [], ""
    for ch in line:
        if _width(hdc, cur + ch)[0] > maxw and cur.strip():
            cut = cur.rfind(" ")
            if cut > len(indent) + 4:                # 띄어쓰기에서 끊을 수 있으면 거기서
                out.append(cur[:cut]); cur = indent + cur[cut + 1:] + ch
            else:
                out.append(cur); cur = indent + ch
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


def print_text(title, body, printer=None, output=None, sub="", size=11, margin_mm=15):
    """→ 쪽 수. 실패하면 RuntimeError."""
    printer = printer or default_printer()
    if not printer:
        raise RuntimeError("기본 프린터가 없습니다")
    hdc = gdi32.CreateDCW("WINSPOOL", printer, None, None)
    if not hdc:
        raise RuntimeError("프린터를 열지 못했습니다: " + printer)
    fonts = []
    try:
        dpi_x = gdi32.GetDeviceCaps(hdc, LOGPIXELSX)
        dpi_y = gdi32.GetDeviceCaps(hdc, LOGPIXELSY)
        pw, ph = gdi32.GetDeviceCaps(hdc, PHYSICALWIDTH), gdi32.GetDeviceCaps(hdc, PHYSICALHEIGHT)
        ox, oy = gdi32.GetDeviceCaps(hdc, PHYSICALOFFSETX), gdi32.GetDeviceCaps(hdc, PHYSICALOFFSETY)
        mx, my = int(margin_mm / 25.4 * dpi_x), int(margin_mm / 25.4 * dpi_y)
        left, right = mx - ox, pw - mx - ox
        top, bottom = my - oy, ph - my - oy
        f_title, f_body, f_small = _font(hdc, size + 5, True), _font(hdc, size), _font(hdc, size - 2)
        fonts = [f_title, f_body, f_small]

        gdi32.SelectObject(hdc, f_body)
        line_h = int(_width(hdc, "가")[1] * 1.35)
        lines = []
        for raw in (body or "").replace("\r\n", "\n").replace("\t", "    ").split("\n"):
            lines += _wrap(hdc, raw.rstrip(), right - left)
        while lines and not lines[-1].strip():
            lines.pop()

        di = DOCINFOW(ctypes.sizeof(DOCINFOW), title, output, None, 0)
        if gdi32.StartDocW(hdc, ctypes.byref(di)) <= 0:
            raise RuntimeError("인쇄를 시작하지 못했습니다 (오류 {})".format(ctypes.get_last_error()))
        page, i = 0, 0
        try:
            while True:
                page += 1
                gdi32.StartPage(hdc)
                y = top
                if page == 1:
                    gdi32.SelectObject(hdc, f_title)
                    gdi32.TextOutW(hdc, left, y, title, len(title))
                    th = _width(hdc, title)[1]
                    if sub:
                        gdi32.SelectObject(hdc, f_small)
                        sw, sh = _width(hdc, sub)
                        gdi32.TextOutW(hdc, right - sw, y + th - sh, sub, len(sub))
                    y += th + int(dpi_y * 0.06)
                    gdi32.MoveToEx(hdc, left, y, None)
                    gdi32.LineTo(hdc, right, y)
                    y += int(dpi_y * 0.12)
                gdi32.SelectObject(hdc, f_body)
                while i < len(lines) and y + line_h <= bottom - line_h:
                    s = lines[i]
                    if s:
                        gdi32.TextOutW(hdc, left, y, s, len(s))
                    y += line_h
                    i += 1
                pg = "- {} -".format(page)
                gdi32.SelectObject(hdc, f_small)
                pw2, _ = _width(hdc, pg)
                gdi32.TextOutW(hdc, (left + right - pw2) // 2, bottom - line_h // 2, pg, len(pg))
                gdi32.EndPage(hdc)
                if i >= len(lines) or page > 30:
                    break
            gdi32.EndDoc(hdc)
        except Exception:
            gdi32.AbortDoc(hdc)
            raise
        return page
    finally:
        for f in fonts:
            gdi32.DeleteObject(f)
        gdi32.DeleteDC(hdc)
