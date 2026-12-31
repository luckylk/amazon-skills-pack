# -*- coding: utf-8 -*-
"""
沙龙 HTML 报告 · 统一渲染组件库
================================
⛔ 存在的理由：本 Skill 原来只有 SKILL.md，没有任何模板资产 ——
   于是每跑一次，模型就得现场重写一套样式。上下文一压缩，写出来的就缩水。
   实测后果（2026-08-07）：同一个 run 里三份报告三套 CSS 变量，
   S4 广告架构只有 17KB / 6 section，契约下限是 50KB / 12 section。

用法：
    from salon_report import Report
    r = Report("标题", "副标题", meta=[("run","..."), ...])
    s = r.section("s-gate", "一、量化闸门")
    s.kpis([("SP Campaign","4",None,"ok"), ...])
    s.table(["项","值"], [["a","b"]])
    r.write("out.html")

三条布局硬规则（SKILL.md §4.0，已内建，⛔ 不要改）：
  ① body 用 overflow-x:clip，⛔ 不用 hidden（hidden 会夺走 sticky 的定位基准）
  ② .layout 限宽并居中，⛔ 限宽不放在 .main 上
  ③ 每个 <table> 必包 .tablewrap —— 本库由 table() 自动完成，漏不了
"""
import io, os, re, html

CSS = """
:root{--bg:#f5f7fb;--card:#fff;--ink:#182433;--muted:#667085;--line:#dbe3ec;
--nav:#182433;--nav2:#22303f;--accent:#0f766e;--accent-bg:#e6f5f3;
--blue:#2563eb;--blue-bg:#eaf1fe;--warn:#b45309;--warn-bg:#fdf3e6;
--danger:#b42318;--danger-bg:#fdeceb;--ok:#177245;--ok-bg:#e8f5ee;
--radius:10px;--shadow:0 1px 3px rgba(24,36,51,.06),0 8px 24px rgba(24,36,51,.05)}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);overflow-x:clip;
 font:14px/1.62 system-ui,-apple-system,"Segoe UI","Microsoft YaHei","PingFang SC",sans-serif}
code,.mono{font-family:Consolas,"Cascadia Mono",ui-monospace,monospace;font-size:.92em}
code{background:#eef2f7;padding:1px 5px;border-radius:4px}

/* ② .layout 限宽居中 —— ⛔ 不要把 max-width 挪到 .main */
.layout{display:grid;grid-template-columns:262px minmax(0,1fr);gap:26px;
 max-width:1780px;margin:0 auto;padding:22px 24px 90px}
.main{width:100%;min-width:0}
@media(max-width:980px){.layout{grid-template-columns:1fr;padding:16px}.side{display:none}}

.side{position:sticky;top:22px;align-self:start;max-height:calc(100vh - 44px);overflow:auto}
.side .box{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);
 padding:14px 12px;box-shadow:var(--shadow)}
.side a{display:block;padding:6px 10px;border-radius:7px;text-decoration:none;color:var(--muted);
 font-size:13px;border-left:3px solid transparent;margin-bottom:1px}
.side a:hover{background:#f1f5f9;color:var(--ink)}
.side a.on{background:var(--accent-bg);color:var(--accent);border-left-color:var(--accent);font-weight:600}
.side .lbl{font-size:11px;letter-spacing:2px;color:#9aa5b4;padding:8px 10px 4px}

.hero{background:linear-gradient(135deg,var(--nav),var(--nav2));color:#fff;
 border-radius:var(--radius);padding:26px 30px;margin-bottom:22px;box-shadow:var(--shadow)}
.hero h1{margin:0 0 6px;font-size:27px;line-height:1.3}
.hero .sub{color:#b6c2d1;font-size:15px}
.hero .meta{margin-top:14px;display:flex;flex-wrap:wrap;gap:8px}
.hero .meta span{background:rgba(255,255,255,.11);border:1px solid rgba(255,255,255,.16);
 border-radius:20px;padding:3px 12px;font-size:12px}

section{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);
 padding:22px 26px;margin-bottom:20px;box-shadow:var(--shadow);scroll-margin-top:20px}
section>h2{margin:0 0 4px;font-size:20px;line-height:1.35}
section>.note{color:var(--muted);font-size:13.5px;margin:0 0 16px}
h3{font-size:15px;margin:20px 0 8px}

.kpirow{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:12px;margin:12px 0}
.kpi{background:#fafbfd;border:1px solid var(--line);border-radius:9px;padding:12px 14px}
.kpi .k{font-size:11.5px;letter-spacing:.6px;color:var(--muted)}
.kpi .v{font-size:25px;font-weight:700;line-height:1.25;font-variant-numeric:tabular-nums}
.kpi .s{font-size:11.5px;color:var(--muted);margin-top:2px}
.kpi.ok .v{color:var(--ok)} .kpi.warn .v{color:var(--warn)}
.kpi.danger .v{color:var(--danger)} .kpi.blue .v{color:var(--blue)}

.barrow{margin:9px 0}
.barrow .top{display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px;gap:12px}
.barrow .top b{font-variant-numeric:tabular-nums;white-space:nowrap}
.bar-track{height:9px;background:#eef2f7;border-radius:6px;overflow:hidden}
.bar-fill{height:100%;border-radius:6px;background:var(--accent)}
.bar-fill.blue{background:var(--blue)} .bar-fill.warn{background:var(--warn)}
.bar-fill.danger{background:var(--danger)} .bar-fill.muted{background:#9aa5b4}

/* ③ 每个表都由 table() 包进 .tablewrap */
.tablewrap{max-width:100%;overflow:auto;border:1px solid var(--line);border-radius:9px;margin:11px 0}
/* 行数多的表给一个滚动窗口，配合吸顶表头 —— ⛔ 没有 max-height 时 sticky 不生效 */
.tablewrap.tall{max-height:74vh}
table{width:100%;min-width:680px;border-collapse:separate;border-spacing:0;font-size:13.5px}
.grid2 .tablewrap table,.grid3 .tablewrap table{min-width:420px}
th,td{padding:8px 12px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#eef3f9;font-weight:600;color:#33455c;font-size:12.5px;white-space:nowrap}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:#fafbfd}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}

/* ⭐ 表头吸顶：往下翻还能看见哪列是哪列 */
thead th{position:sticky;top:0;z-index:3;box-shadow:inset 0 -1px 0 var(--line)}
/* ⭐ 首列冻结：横向拉的时候还知道这行是哪个词 */
.tablewrap.freeze tbody td:first-child,
.tablewrap.freeze thead th:first-child{position:sticky;left:0;z-index:2;background:var(--card)}
.tablewrap.freeze thead th:first-child{z-index:4;background:#eef3f9}
.tablewrap.freeze tbody tr:hover td:first-child{background:#fafbfd}
.tablewrap.freeze tbody td:first-child::after{content:"";position:absolute;top:0;right:0;bottom:0;
 width:6px;transform:translateX(100%);pointer-events:none;
 background:linear-gradient(to right,rgba(24,36,51,.09),transparent)}
/* 宽表里单元格不要挤成一列一个字 */
.tablewrap.wide td,.tablewrap.wide th{white-space:normal;min-width:82px}
.tablewrap.wide td:first-child{min-width:150px}

details{border:1px solid var(--line);border-radius:9px;margin:12px 0;background:#fafbfd}
details>summary{cursor:pointer;padding:11px 15px;font-weight:600;font-size:13.5px;list-style:none}
details>summary::-webkit-details-marker{display:none}
details>summary::before{content:"▸ ";color:var(--accent)}
details[open]>summary::before{content:"▾ "}
details>.inner{padding:0 15px 13px}
details .tablewrap{margin-top:0}

.callout{border-radius:9px;padding:12px 16px;margin:11px 0;border-left:4px solid}
.callout.ok{background:var(--ok-bg);border-color:var(--ok)}
.callout.warn{background:var(--warn-bg);border-color:var(--warn)}
.callout.danger{background:var(--danger-bg);border-color:var(--danger)}
.callout.info{background:var(--blue-bg);border-color:var(--blue)}
.callout b{color:inherit}

.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}

.pill{display:inline-block;padding:1px 9px;border-radius:20px;font-size:11.5px;font-weight:600;
 border:1px solid;white-space:nowrap}
.pill.ok{background:var(--ok-bg);color:var(--ok);border-color:#aad9bd}
.pill.warn{background:var(--warn-bg);color:var(--warn);border-color:#f0d09a}
.pill.danger{background:var(--danger-bg);color:var(--danger);border-color:#f3bcbc}
.pill.muted{background:#eef2f7;color:var(--muted);border-color:var(--line)}

.tree{font-family:Consolas,ui-monospace,monospace;font-size:13px;background:#fafbfd;
 border:1px solid var(--line);border-radius:9px;padding:15px 18px;overflow-x:auto;margin:12px 0}
.tree .lv0{font-weight:700;color:var(--nav)}
.tree .lv1{color:var(--accent);font-weight:600}
.tree .lv2{color:var(--muted)}
.tree .bud{color:var(--blue);font-weight:600}
.tree .none{color:var(--danger);font-weight:600}

.chartwrap{background:#fafbfd;border:1px solid var(--line);border-radius:9px;padding:14px;margin:12px 0}
.chartwrap .ttl{font-size:12.5px;color:var(--muted);margin-bottom:6px}
.foot{text-align:center;color:var(--muted);font-size:12.5px;padding:26px 0 8px}
"""

def esc(x):
    return html.escape(str(x), quote=False)

class Section(object):
    def __init__(self, sid, title, note=None):
        self.id, self.title, self.note, self.buf = sid, title, note, []

    def raw(self, h):
        self.buf.append(h); return self

    def p(self, text):
        return self.raw('<p style="margin:9px 0">%s</p>' % text)

    def h3(self, t):
        return self.raw('<h3>%s</h3>' % esc(t))

    def kpis(self, items):
        """items: [(label, value, sub|None, tone|None)] tone: ok/warn/danger/blue"""
        cells = []
        for it in items:
            lab, val = it[0], it[1]
            sub = it[2] if len(it) > 2 else None
            tone = it[3] if len(it) > 3 else None
            cells.append('<div class="kpi%s"><div class="k">%s</div><div class="v">%s</div>%s</div>' % (
                ' ' + tone if tone else '', esc(lab), val,
                '<div class="s">%s</div>' % esc(sub) if sub else ''))
        return self.raw('<div class="kpirow">%s</div>' % ''.join(cells))

    def bar(self, label, value, maxv, right=None, tone=None):
        pct = 0 if not maxv else max(0.0, min(100.0, 100.0 * float(value) / float(maxv)))
        return self.raw(
            '<div class="barrow"><div class="top"><span>%s</span><b>%s</b></div>'
            '<div class="bar-track"><div class="bar-fill%s" style="width:%.1f%%"></div></div></div>' % (
                esc(label), esc(right if right is not None else value),
                ' ' + tone if tone else '', pct))

    # 超过这么多行就给滚动窗口 + 吸顶表头；超过这么多列就冻结首列并放宽列宽
    TALL_ROWS, WIDE_COLS = 12, 7

    def table(self, headers, rows, align=None, minw=None):
        """align: 每列 'l'/'n'（n = 右对齐数字列）
        自动处理：行多 → .tall（滚动窗口，表头吸顶）；列多 → .wide + .freeze（首列冻结）"""
        align = align or ['l'] * len(headers)
        th = ''.join('<th%s>%s</th>' % (' class="n"' if a == 'n' else '', esc(h))
                     for h, a in zip(headers, align))
        trs = []
        for r in rows:
            tds = ''.join('<td%s>%s</td>' % (' class="n"' if a == 'n' else '', c)
                          for c, a in zip(r, align))
            trs.append('<tr>%s</tr>' % tds)
        ncol = len(headers)
        cls = ['tablewrap']
        wide = ncol >= self.WIDE_COLS
        # ⛔ 行数不是对的判据：宽表每格都折行，5 行也能占满一屏 —— 宽表一律给滚动窗口
        if len(rows) > self.TALL_ROWS or (wide and len(rows) > 3): cls.append('tall')
        if wide: cls += ['wide', 'freeze']
        # 列宽随列数走：列多了还挤在 680px 里，每列就只剩几十像素，中文会一列一个字
        if minw is None and ncol >= self.WIDE_COLS:
            minw = max(680, 96 * ncol + 70)
        style = ' style="min-width:%dpx"' % minw if minw else ''
        return self.raw('<div class="%s"><table%s><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
                        % (' '.join(cls), style, th, ''.join(trs)))

    def details(self, summary, inner_html, open_=False):
        return self.raw('<details%s><summary>%s</summary><div class="inner">%s</div></details>'
                        % (' open' if open_ else '', esc(summary), inner_html))

    def details_table(self, summary, headers, rows, align=None, open_=False):
        sub = Section('_', '_')
        sub.table(headers, rows, align)
        return self.details(summary, ''.join(sub.buf), open_)

    def callout(self, kind, html_):
        return self.raw('<div class="callout %s">%s</div>' % (kind, html_))

    def tree(self, lines):
        return self.raw('<div class="tree">%s</div>' % '<br>'.join(lines))

    def donut(self, pct, center, caption, tone='#0f766e'):
        r, c = 52, 60
        circ = 2 * 3.14159265 * r
        off = circ * (1 - max(0.0, min(1.0, pct / 100.0)))
        return self.raw(
            '<div class="chartwrap"><div class="ttl">%s</div>'
            '<svg viewBox="0 0 120 120" width="132" height="132" role="img" aria-label="%s">'
            '<circle cx="%d" cy="%d" r="%d" fill="none" stroke="#eef2f7" stroke-width="14"/>'
            '<circle cx="%d" cy="%d" r="%d" fill="none" stroke="%s" stroke-width="14" '
            'stroke-linecap="round" stroke-dasharray="%.2f" stroke-dashoffset="%.2f" '
            'transform="rotate(-90 %d %d)"/>'
            '<text x="60" y="58" text-anchor="middle" font-size="21" font-weight="700" fill="#182433">%s</text>'
            '<text x="60" y="76" text-anchor="middle" font-size="10" fill="#667085">%s</text>'
            '</svg></div>' % (esc(caption), esc(caption), c, c, r, c, c, r, tone,
                              circ, off, c, c, esc(center), esc(caption[:14])))

    def hbars_svg(self, title, pairs, tone='#2563eb'):
        """pairs: [(label, value)] —— 画成 svg 条形图"""
        if not pairs: return self
        mx = max(v for _, v in pairs) or 1
        rowh, padl, w = 22, 190, 640
        h = rowh * len(pairs) + 12
        parts = []
        for i, (lab, v) in enumerate(pairs):
            y = i * rowh + 8
            bw = (w - padl - 70) * (float(v) / mx)
            parts.append('<text x="0" y="%d" font-size="11.5" fill="#46546a">%s</text>' % (y + 10, esc(lab[:30])))
            parts.append('<rect x="%d" y="%d" width="%.1f" height="12" rx="3" fill="%s"/>' % (padl, y + 1, bw, tone))
            parts.append('<text x="%.1f" y="%d" font-size="11" fill="#667085">%s</text>' % (padl + bw + 6, y + 10, '{:,}'.format(v)))
        return self.raw('<div class="chartwrap"><div class="ttl">%s</div>'
                        '<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="%s">%s</svg></div>'
                        % (esc(title), w, h, esc(title), ''.join(parts)))

    def render(self):
        note = '<p class="note">%s</p>' % self.note if self.note else ''
        return '<section id="%s"><h2>%s</h2>%s%s</section>' % (
            self.id, esc(self.title), note, ''.join(self.buf))

class Report(object):
    def __init__(self, title, subtitle='', meta=None, foot=''):
        self.title, self.subtitle = title, subtitle
        self.meta = meta or []
        self.foot = foot
        self.sections = []

    def section(self, sid, title, note=None):
        s = Section(sid, title, note); self.sections.append(s); return s

    def render(self):
        nav = ''.join('<a href="#%s">%s</a>' % (s.id, esc(s.title)) for s in self.sections)
        meta = ''.join('<span>%s</span>' % esc(m) for m in self.meta)
        body = ''.join(s.render() for s in self.sections)
        # ⛔ 不用 % 格式化 —— CSS 里全是 % 号（width:100% 等），会把格式化撑爆
        return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1">'
                '<title>' + esc(self.title) + '</title><style>' + CSS + '</style></head>'
                '<body><div class="layout">'
                '<aside class="side"><div class="box"><div class="lbl">本页目录</div>' + nav + '</div></aside>'
                '<main class="main"><div class="hero"><h1>' + esc(self.title) + '</h1>'
                '<div class="sub">' + esc(self.subtitle) + '</div>'
                '<div class="meta">' + meta + '</div></div>' + body +
                '<div class="foot">' + esc(self.foot) + '</div></main></div>'
                '<script>(function(){var ls=[].slice.call(document.querySelectorAll(".side a"));'
                'var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)'
                'ls.forEach(function(l){l.classList.toggle("on",l.getAttribute("href")==="#"+e.target.id)})})},'
                '{rootMargin:"0px 0px -72% 0px"});'
                '[].slice.call(document.querySelectorAll("section")).forEach(function(s){io.observe(s)})})();'
                '</script></body></html>')

    def write(self, path):
        d = os.path.dirname(path)
        if d and not os.path.isdir(d): os.makedirs(d)
        io.open(path, 'w', encoding='utf-8').write(self.render())
        return self.selfcheck(path)

    @staticmethod
    def selfcheck(path):
        """契约 self_check_command 的等价实现"""
        s = io.open(path, encoding='utf-8').read()
        return dict(size_kb=os.path.getsize(path) // 1024,
                    section=len(re.findall(r'<section', s)),
                    kpi=len(re.findall(r'class="kpi', s)),
                    details=len(re.findall(r'<details', s)),
                    bar=len(re.findall(r'barrow|bar-fill|barfill', s)),
                    svg=len(re.findall(r'<svg', s)),
                    table=len(re.findall(r'<table', s)),
                    tablewrap=len(re.findall(r'class="tablewrap', s)))
