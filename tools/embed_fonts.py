# -*- coding: utf-8 -*-
"""글꼴을 web/index.html 안에 base64 로 심는다.

왜 필요한가
    지금까지는 Google Fonts CDN 을 <link> 로 불러왔다. 이 앱은 완전 오프라인이고
    안드로이드 래핑 때 INTERNET 권한도 뺄 계획이라, CDN 을 그대로 두면 앱 안에서는
    글꼴이 **무조건** 깨진다. 그래서 실제로 쓰는 글자만 골라 파일 안에 넣는다.

무엇을 하는가
    1. index.html 에 실제로 등장하는 글자를 모두 모은다 (주석까지 포함 — 여유분)
    2. Jua / 고운돋움(400) · Gothic A1 Medium(굵은 자리) 원본을 내려받아 tools/.fontcache/ 에 둔다
    3. 그 글자들만 남기고 woff2 로 줄인다 (pyftsubset)
    4. base64 로 <style> 맨 앞에 @font-face 로 심는다
    5. CDN <link> 세 줄을 지운다

언제 다시 돌리는가
    ⚠ 화면에 나오는 **한글 문구를 새로 추가했다면 반드시 다시 돌린다.**
    서브셋에 없는 글자는 시스템 글꼴로 떨어져 톤이 깨진다.

    python tools/embed_fonts.py

여러 번 돌려도 안전하다 (기존 임베드 블록을 지우고 다시 만든다).

글꼴 라이선스: Jua, 고운돋움, Gothic A1, Zen Maru Gothic 모두 SIL Open Font License 1.1 — 임베드·재배포 가능.
"""
import base64
import io
import os
import re
import subprocess
import sys
import urllib.request

ROOT  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML  = os.path.join(ROOT, 'web', 'index.html')
CACHE = os.path.join(ROOT, 'tools', '.fontcache')

START = '/* FONTS-EMBED-START — tools/embed_fonts.py 가 만든다. 직접 고치지 말 것 */'
END   = '/* FONTS-EMBED-END */'

BASE = 'https://raw.githubusercontent.com/google/fonts/main/'
FACES = [
    # (글꼴 이름, 굵기, 원본 경로)
    ('Jua',       400, 'ofl/jua/Jua-Regular.ttf'),
    # 본문 = 소담 기본 글씨체 고운돋움(2026-09-30 사용자 1-1). 고운돋움엔 굵은 판이 없어
    # 굵은 자리(700)는 Gothic A1 Medium 을 같은 이름으로 얹는다 — 안 그러면 브라우저가
    # 억지로 굵게 그려 글자가 뭉갠다(작업실과 같은 방식)
    # 400 은 소담 공용판(같은 글자 + 「」『』〈〉《》•♡♥ — 원본엔 「」 가 없다 · 2026-10-01 두바퀴환승 함정).
    # 'local:' 은 이 PC 의 공용 글꼴 폴더에서 바로 읽는다(OFL · 같은 이름으로 얹는다)
    ('Gowun Dodum', 400, 'local:C:/SYA/tools/fonts/GowunDodum-Sodam.ttf'),
    ('Gowun Dodum', 700, 'ofl/gothica1/GothicA1-Medium.ttf'),
    # 일본어(2026-12-29 사용자 2-1). 가나·한자·일본어 문장부호만 넣는다 — 영문·숫자는 위 글꼴이 그린다
    ('Zen Maru Title',  400, 'ofl/zenmarugothic/ZenMaruGothic-Black.ttf'),
    ('Zen Maru Gothic', 400, 'ofl/zenmarugothic/ZenMaruGothic-Regular.ttf'),
    ('Zen Maru Gothic', 700, 'ofl/zenmarugothic/ZenMaruGothic-Bold.ttf'),
]

# 화면에 안 쓰더라도 넣어 두는 최소 글자 (숫자·문장부호·자주 쓸 낱말)
EXTRA = (
    '0123456789'
    'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
    ' !"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~'
    '·—–…“”‘’•×÷±°'
    '가나다라마바사아자차카타파하'
    '점수승리무패다시시작준비끝판번째초분'
)


def log(msg):
    print(msg)


def fetch(path):
    """원본 ttf 를 내려받아 캐시에 둔다."""
    if path.startswith('local:'):
        local = path[6:]
        if not os.path.exists(local):      # 맥에는 C: 가 없다 — 옆 저장소(콕콕단어)의 같은 파일을 쓴다
            local = os.path.join(ROOT, '..', 'wordbook', 'assets', 'fonts', os.path.basename(local))
        if not os.path.exists(local):
            sys.exit('공용 글꼴이 없다: ' + local)
        return local
    if not os.path.isdir(CACHE):
        os.makedirs(CACHE)
    dest = os.path.join(CACHE, os.path.basename(path))
    if os.path.exists(dest) and os.path.getsize(dest) > 100000:
        return dest
    log('  받는 중 %s' % os.path.basename(path))
    req = urllib.request.Request(BASE + path, headers={'User-Agent': 'kungjjak-build'})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, 'wb') as f:
        f.write(r.read())
    return dest


def strip_embed(s):
    """이미 심어 둔 블록을 걷어낸다 (다시 돌릴 수 있게)."""
    i, j = s.find(START), s.find(END)
    if i == -1 or j == -1:
        return s
    return s[:i] + s[j + len(END):].lstrip('\n')


def strip_cdn(s):
    """CDN <link> 세 줄과 그 위 경고 주석을 지운다."""
    s = re.sub(
        r'<!-- ⚠ 출시 전 반드시 교체.*?-->\n', '', s, flags=re.S)
    s = re.sub(
        r'<link rel="preconnect" href="https://fonts\.(googleapis|gstatic)\.com"[^>]*>\n',
        '', s)
    s = re.sub(
        r'<link href="https://fonts\.googleapis\.com/css2\?[^"]*" rel="stylesheet">\n',
        '', s)
    return s


def subset(ttf, chars, out):
    txt = out + '.chars.txt'
    io.open(txt, 'w', encoding='utf-8').write(chars)
    cmd = [
        sys.executable, '-m', 'fontTools.subset', ttf,
        '--text-file=' + txt,
        '--output-file=' + out,
        '--flavor=woff2',
        '--no-hinting',
        '--desubroutinize',
        '--drop-tables+=DSIG',
        '--name-IDs=',
        '--layout-features=*',
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        print(r.stdout.decode('utf-8', 'replace'))
        print(r.stderr.decode('utf-8', 'replace'))
        sys.exit('서브셋 실패: ' + ttf)
    os.remove(txt)
    return os.path.getsize(out)


def main():
    s = io.open(HTML, encoding='utf-8').read()
    before = len(s.encode('utf-8'))

    s = strip_embed(s)
    s = strip_cdn(s)

    # 파일에 등장하는 모든 글자 + 최소 보장 글자
    chars = set(s) | set(EXTRA)
    chars = {c for c in chars if c not in '\r\n\t'}
    hangul = sorted(c for c in chars if '가' <= c <= '힣')
    log('글자 %d 자 (그중 한글 %d 자)' % (len(chars), len(hangul)))

    text = ''.join(sorted(chars))
    kana = ''.join(chr(c) for c in range(0x3041, 0x30FF))    # 가나는 문구를 바꿔도 안 빠지게 모두
    ja = ''.join(sorted(set(kana) | {c for c in chars if '\u3000' <= c <= '\u30ff' or '\u4e00' <= c <= '\u9fff' or '\uff00' <= c <= '\uffef'}))
    blocks, total = [], 0
    for family, weight, path in FACES:
        ttf = fetch(path)
        out = os.path.join(CACHE, os.path.basename(path).replace('.ttf', '.sub.woff2'))
        size = subset(ttf, ja if family.startswith('Zen Maru') else text, out)
        total += size
        b64 = base64.b64encode(open(out, 'rb').read()).decode('ascii')
        log('  %-12s %s  %6.1f KB' % (family, weight, size / 1024.0))
        blocks.append(
            "@font-face{font-family:'%s';font-style:normal;font-weight:%d;"
            "font-display:block;\n  src:url(data:font/woff2;base64,%s) format('woff2')}"
            % (family, weight, b64))

    embed = START + '\n' + '\n'.join(blocks) + '\n' + END + '\n'

    if '<style>\n' not in s:
        sys.exit('<style> 를 못 찾았다')
    s = s.replace('<style>\n', '<style>\n' + embed, 1)

    io.open(HTML, 'w', encoding='utf-8', newline='').write(s)
    after = len(s.encode('utf-8'))
    log('\nwoff2 합계 %.1f KB → index.html %.0f KB → %.0f KB'
        % (total / 1024.0, before / 1024.0, after / 1024.0))


if __name__ == '__main__':
    main()
