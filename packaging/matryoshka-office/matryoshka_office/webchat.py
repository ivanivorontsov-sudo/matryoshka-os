import json
import os
import re
import time

from . import ai, tools

SITES = [
    {"id": "gemini", "name": "Google Gemini", "url": "https://gemini.google.com/app", "guest": True},
    {"id": "deepseek", "name": "DeepSeek", "url": "https://chat.deepseek.com/", "guest": False},
    {"id": "chatgpt", "name": "ChatGPT", "url": "https://chatgpt.com/", "guest": True},
    {"id": "qwen", "name": "Qwen Chat", "url": "https://chat.qwen.ai/", "guest": False},
    {"id": "claude", "name": "Claude", "url": "https://claude.ai/new", "guest": False},
    {"id": "grok", "name": "Grok", "url": "https://grok.com/", "guest": True},
    {"id": "gigachat", "name": "GigaChat", "url": "https://giga.chat/", "guest": False},
    {"id": "alice", "name": "Алиса (Яндекс)", "url": "https://alice.yandex.ru/", "guest": True},
    {"id": "mistral", "name": "Mistral Le Chat", "url": "https://chat.mistral.ai/chat", "guest": False},
    {"id": "perplexity", "name": "Perplexity", "url": "https://www.perplexity.ai/", "guest": True},
    {"id": "duckai", "name": "Duck.ai (без входа)", "url": "https://duck.ai/", "guest": True},
    {"id": "kimi", "name": "Kimi", "url": "https://www.kimi.com/", "guest": False},
    {"id": "custom", "name": "Свой адрес", "url": "", "guest": True},
]

DEFAULT_SITE = "gemini"
MAX_STEPS = 8

CAPTURE_JS = r"""(()=>{if(window.__pp&&window.__pp.v===5)return 'ready';
const host=window.__ppForce||location.host;
const SITE=/gemini/.test(host)?'gemini':/mistral/.test(host)?'mistral':/perplexity/.test(host)?'perplexity':/kimi/.test(host)?'kimi':/duck/.test(host)?'duck':/chatgpt/.test(host)?'chatgpt':/deepseek/.test(host)?'deepseek':/giga/.test(host)?'gigachat':/alice\.yandex/.test(host)?'alice':/qwen/.test(host)?'qwen':/claude/.test(host)?'claude':/grok/.test(host)?'grok':'other';
const SEL={
 deepseek:'.ds-markdown',
 claude:'.font-claude-response,.font-claude-message,[data-is-streaming] .standard-markdown',
 grok:'[class*=items-start] .message-bubble,.message-bubble',
 qwen:'.response-message-content,.qwen-markdown,#response-content-container,.chat-response-message',
 gigachat:'[class*=Markdown],[class*=markdown],[class*=assistant],[class*=bot-message],[class*=BotMessage],[data-author=assistant],[data-role=assistant]',
 alice:'[class*=markdown],[class*=Markdown],[class*=message],[class*=answer]',
 gemini:'message-content .markdown,model-response .markdown,.model-response-text,structured-content-container .markdown,model-response message-content',
 mistral:'[data-message-author-role=assistant] .prose,.markdown-container-style',
 perplexity:'[id^=markdown-content],.prose',
 kimi:'.segment-assistant .markdown,.chat-content-item-assistant .markdown',
 duck:'[class*=message] [class*=markdown],.VrBPSncUavA1d7C9kAc5',
 chatgpt:'[data-message-author-role=assistant] .markdown',
 other:'.markdown,[class*=markdown],[data-message-author-role=assistant]'
};
const GEN='.ds-markdown,.markdown,[class*=markdown],[class*=message-content],[class*=font-claude-response],.message-bubble,[data-message-author-role=assistant],model-response';
const JUNK=/^(Войдите,? чтобы чат сохранился|Войти|Копировать|Скопировать|Copy|Copied|Скопировано|json|javascript|js|Ответ сгенерирован.*|ГигаЧат может ошибаться.*|.*может ошибаться.*проверяйте.*|Regenerate|Повторить|Поделиться|Share)$/i;
const norm=s=>String(s||'').replace(/\s+/g,' ').trim();
const vis=e=>{if(!e||!e.getClientRects().length)return false;const s=getComputedStyle(e);return s.visibility!=='hidden'&&s.display!=='none'};
function ext(n){let o='';const w=x=>{if(x.nodeType===3){o+=x.nodeValue;return}if(x.nodeType!==1)return;const t=x.tagName;
 if(/^(BUTTON|SVG|svg|STYLE|SCRIPT|TEXTAREA|INPUT|NOSCRIPT|IMG|NAV|FOOTER)$/.test(t)||x.getAttribute('contenteditable')==='true'||x.getAttribute('role')==='button'&&!x.querySelector('pre,code'))return;
 if(t==='PRE'){o+='\n```\n'+x.textContent.replace(/\n$/,'')+'\n```\n';return}
 if(t==='BR'){o+='\n';return}
 const b=/^(DIV|P|LI|H[1-6]|TR|UL|OL|TABLE|BLOCKQUOTE|SECTION|ARTICLE|HEADER|DL|DT|DD|HR)$/.test(t);if(b)o+='\n';if(t==='LI')o+='• ';
 for(const c of x.childNodes)w(c);if(t==='TD'||t==='TH')o+='\t';if(b)o+='\n'};w(n);
 return o.split('\n').map(l=>l.replace(/[ \t\u00a0]+$/,'')).filter(l=>!JUNK.test(l.trim())).join('\n').replace(/\n{3,}/g,'\n\n').trim()}
function editor(){
 const list=['rich-textarea .ql-editor','div[contenteditable=true][role=textbox]','textarea[placeholder]','[contenteditable=true][aria-label]','#ask-input','textarea','[contenteditable=true]','div[role=textbox]'];
 for(const s of list){try{const c=[...document.querySelectorAll(s)].filter(vis);if(c.length)return c[c.length-1]}catch(e){}}
 const W=innerWidth,H=innerHeight;
 for(let y=H-40;y>H*0.45;y-=30){for(const x of [W/2,W*0.4,W*0.6,W*0.3]){let e=document.elementFromPoint(x,y);for(let i=0;i<4&&e;i++,e=e.parentElement){if(e.isContentEditable||/^(TEXTAREA|INPUT)$/.test(e.tagName))return e}}}
 return null;
}
function composer(ed){let e=ed;for(let i=0;i<7&&e&&e.parentElement;i++){e=e.parentElement;if(e.tagName==='FORM'||e.querySelectorAll('button').length>=2)return e}return ed&&ed.parentElement}
function busy(){
 if(SITE==='claude'&&document.querySelector('[data-is-streaming=true]'))return true;
 if(SITE==='gemini'&&document.querySelector('.stop-icon,mat-icon[fonticon=stop],button[aria-label*="Stop"],button[aria-label*="Остановить"]'))return true;
 return [...document.querySelectorAll('button,[role=button]')].some(b=>vis(b)&&/(^|\W)(stop|остановить|прервать|стоп)/i.test((b.getAttribute('aria-label')||'')+' '+(b.title||'')+' '+(b.getAttribute('data-testid')||'')+' '+(b.innerText||'').slice(0,30)))
}
const st={head:'',before:0,snap:'',t0:0,oldCodes:new Set(),oldAns:new Set()};
const key=t=>norm(t).slice(0,400);
function siteList(){try{return [...document.querySelectorAll(SEL[SITE])].filter(e=>!e.parentElement.closest(SEL[SITE]))}catch(e){return[]}}
function isPrompt(t){const n=norm(t);return !n||st.head&&(n.startsWith(st.head)||st.head.startsWith(n.slice(0,60)))}
function bySelector(){const a=siteList();if(!a.length)return '';const t=ext(a[a.length-1]);if(a.length<=st.before&&st.oldAns.has(key(t)))return '';return isPrompt(t)||st.oldAns.has(key(t))?'':t}
function heuristic(){const ed=editor(),cp=ed&&composer(ed);let best=null,bl=0;
 for(const e of document.body.querySelectorAll('*')){if(e.hasAttribute('data-pp-old')||!vis(e)||/^(SCRIPT|STYLE|BUTTON|svg|SVG|PRE|CODE|SPAN)$/.test(e.tagName))continue;
  if(cp&&(e.contains(cp)||cp.contains(e)))continue;const it=norm(e.innerText);if(it.length<15)continue;
  if(st.head&&it.includes(st.head.slice(0,50)))continue;if(st.snap.includes(it.slice(0,80))||st.oldAns.has(key(it)))continue;if(it.length>25000)continue;
  if(it.length>bl){bl=it.length;best=e}}
 return best?ext(best):''}
function lastAny(){const a=siteList();if(a.length)return {text:ext(a[a.length-1]),method:'selector:'+SITE};const g=[...document.querySelectorAll(GEN)].filter(vis);if(g.length)return {text:ext(g[g.length-1]),method:'generic'};return {text:'',method:'none'}}
window.__pp={v:5,site:SITE,
 acceptGuest(){const b=[...document.querySelectorAll('button,[role=button],a')].find(x=>vis(x)&&/^(i agree|agree|accept|accept all|got it|start|get started|start chatting|continue|next|принять|согласен|понятно|начать|продолжить|далее|stay logged out|остаться без входа)$/i.test((x.innerText||'').trim()));if(b){b.click();return b.innerText}return ''},
 stop(){const b=[...document.querySelectorAll('button,[role=button]')].find(x=>vis(x)&&/(^|\W)(stop|остановить|прервать|стоп)/i.test((x.getAttribute('aria-label')||'')+' '+(x.title||'')+' '+(x.getAttribute('data-testid')||'')));if(b){b.click();return 1}return 0},
 mark(p){st.head=norm(p).slice(0,80);st.before=siteList().length;st.snap=norm(document.body.innerText);st.t0=Date.now();st.oldCodes=new Set([...document.querySelectorAll('pre,code')].map(e=>key(e.textContent)));st.oldAns=new Set(siteList().map(e=>key(ext(e))));
  document.body.querySelectorAll('*').forEach(e=>e.setAttribute('data-pp-old',''));return JSON.stringify({site:SITE,before:st.before,editor:!!editor()})},
 send(p){const ed=editor();if(!ed)return 'noinput';ed.focus();
  if(ed.tagName==='TEXTAREA'){const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;set.call(ed,p);ed.dispatchEvent(new Event('input',{bubbles:true}));ed.dispatchEvent(new Event('change',{bubbles:true}))}
  else{document.execCommand('selectAll',false);document.execCommand('insertText',false,p);if(norm(ed.innerText).length<5){ed.textContent=p;ed.dispatchEvent(new InputEvent('input',{bubbles:true,data:p,inputType:'insertText'}))}}
  setTimeout(()=>{
   const cp=composer(ed)||document;const bs=[...cp.querySelectorAll('button,[role=button]')].filter(b=>vis(b)&&!b.disabled&&b.getAttribute('aria-disabled')!=='true');
   let btn=bs.find(b=>/send|отправ|submit/i.test((b.getAttribute('aria-label')||'')+' '+(b.title||'')+' '+(b.getAttribute('data-testid')||'')+' '+String(b.className||'')+' '+(b.id||'')+' '+(b.getAttribute('type')==='submit'?'submit':'')));
   if(!btn)btn=[...document.querySelectorAll('button.send-button,button[aria-label],button[type=submit]')].reverse().find(b=>vis(b)&&!b.disabled&&/send|отправ|submit/i.test((b.getAttribute('aria-label')||'')+' '+String(b.className||'')+(b.getAttribute('type')||'')));
   if(btn){btn.click();return}
   for(const ty of ['keydown','keypress','keyup'])ed.dispatchEvent(new KeyboardEvent(ty,{key:'Enter',code:'Enter',keyCode:13,which:13,bubbles:true,cancelable:true}));
  },700);
  return 'ok'},
 poll(){let t='',m='selector:'+SITE;const al=siteList();const lastA=al.length>st.before||al.length&&!st.oldAns.has(key(ext(al[al.length-1])))?al[al.length-1]:null;
  const root=lastA||document;const pr=[...root.querySelectorAll('pre,code')].filter(e=>!e.hasAttribute('data-pp-old')&&!st.oldCodes.has(key(e.textContent))&&vis(e)&&!e.closest('textarea,[contenteditable=true]')&&/[{}]/.test(e.textContent));
  if(pr.length){t='```\n'+pr[pr.length-1].textContent.trim()+'\n```';m='selector:newcode'}
  if(!t)t=bySelector();if(!t){t=heuristic();m='heuristic'}
  return JSON.stringify({text:t,busy:busy(),method:m,n:al.length,newer:al.length>st.before,len:document.body.innerText.length})},
 grab(){const s=String(getSelection()||'').trim();if(s.length>10)return JSON.stringify({text:s,method:'selection'});
  const a=lastAny();if(a.text&&!isPrompt(a.text))return JSON.stringify(a);const h=heuristic();return JSON.stringify({text:h||a.text,method:h?'heuristic':a.method})}
};
return 'installed';
})();"""

RULES = (
    'ПРАВИЛА ОТВЕТА: ответь строго одним блоком ```json\n'
    '{"say":"кратко что сделано","actions":[{"tool":"имя_инструмента","args":{...}}],"done":true}\n'
    '```\n'
    'Без лишнего текста, без сносок [1] и без поиска в интернете. '
    'Если задачу нужно выполнить за несколько шагов, укажи "done":false — офис выполнит действия и пришлёт результат для следующего шага. '
    'Если правок больше нет, верни "actions":[] и "done":true.'
)


def site_by_id(site_id):
    for item in SITES:
        if item["id"] == site_id:
            return item
    return SITES[0]


def profile_dir(site_id):
    root = os.environ.get("MATRYOSHKA_WEBCHAT_DIR") or os.path.join(
        os.path.expanduser("~"), ".local", "share", "matryoshka", "office-webchat"
    )
    safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", site_id or DEFAULT_SITE)
    path = os.path.join(root, safe)
    os.makedirs(path, exist_ok=True)
    return path


def extract_json_reply(raw_text):
    text = str(raw_text or "").strip()
    blocks = re.findall(r"```[a-zA-Z0-9_-]*\s*\n([\s\S]*?)```", text)
    for block in reversed(blocks):
        if "{" in block or "[" in block:
            return block.strip()
    return text


def parse_step(raw_text, kind=None):
    extracted = extract_json_reply(raw_text)
    data = ai.parse_reply(extracted, kind=kind, strict=False)
    done = True
    try:
        from . import replyfix
        obj = replyfix.pick(replyfix.clean(extracted))
        if isinstance(obj, dict):
            if "done" in obj:
                done = bool(obj.get("done"))
            act = obj.get("action")
            if isinstance(act, dict) and str(act.get("type") or "").lower() == "done":
                done = True
                if not data.get("say") and isinstance(act.get("answer"), str):
                    data["say"] = act["answer"]
    except Exception:
        pass
    data["done"] = done
    data["raw"] = extracted
    return data


def build_prompt(session, user_prompt, step=0, history=None, budget=18000):
    kind = getattr(session.doc, "kind", None) or "letter"
    kind_name = {"letter": "Письмо (документ .docx)", "book": "Таблицы (книга .xlsx)", "deck": "Презентации (слайды .pptx)"}.get(kind, kind)
    catalog = tools.catalog(kind)
    doc_json = json.dumps(session.doc.structure(), ensure_ascii=False, default=str, separators=(",", ":"))
    if step == 0:
        header = (
            "Ты — ИИ-редактор офисного пакета «Матрёшка». Редактируешь документ вида: %s.\n"
            "Меняй документ только инструментами из списка ниже. Индексы абзацев, таблиц, строк и слайдов начинаются с нуля. "
            "Цвет — 6 шестнадцатеричных цифр без решётки.\n"
            "Письмо: каждый заголовок — отдельный insert_paragraph со style Heading1 или Heading2, текст — свой абзац, списки — set_list, таблицы — insert_table.\n"
            "Таблицы: set_range / set_sheet_cell / set_formula / format_cell / add_chart / create_pivot.\n"
            "Презентации: add_slide / set_slide_title / set_slide_body / add_slide_shape / add_slide_table / set_theme.\n"
            "Для тонких правок OOXML доступны list_parts, read_part, replace_in_part.\n\n"
        ) % kind_name
        tail = "\n\nЗАДАЧА ПОЛЬЗОВАТЕЛЯ:\n%s\n\n%s" % (user_prompt, RULES)
        room = max(1500, budget - len(header) - len(catalog) - len(tail) - 100)
        if len(doc_json) > room:
            doc_json = doc_json[:room] + " …(документ обрезан)"
        return header + "ТЕКУЩИЙ ДОКУМЕНТ:\n" + doc_json + "\n\nИНСТРУМЕНТЫ:\n" + catalog + tail
    summary = "\n".join(history or [])
    room = max(1500, budget - len(summary) - len(RULES) - 400)
    if len(doc_json) > room:
        doc_json = doc_json[:room] + " …(документ обрезан)"
    return (
        "ШАГ %d ВЫПОЛНЕН. РЕЗУЛЬТАТ:\n%s\n\nОБНОВЛЁННЫЙ ДОКУМЕНТ:\n%s\n\n"
        "Продолжай задачу «%s» или заверши (done:true).\n\n%s"
    ) % (step, summary or "выполнено", doc_json, user_prompt[:400], RULES)


def webengine_available():
    try:
        import importlib.util
        return importlib.util.find_spec("PyQt6.QtWebEngineWidgets") is not None
    except Exception:
        return False


def _user_agent():
    return (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )


def create_window(parent=None, site_id=None, custom_url=""):
    if not webengine_available():
        return None
    from PyQt6.QtCore import QTimer, QUrl, pyqtSignal
    from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWidgets import (
        QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
    )

    class _PopupDialog(QDialog):
        def __init__(self, owner, profile):
            super().__init__(owner)
            self.setWindowTitle("Вход в веб-чат — Матрёшка Офис")
            self.resize(540, 720)
            box = QVBoxLayout(self)
            box.setContentsMargins(0, 0, 0, 0)
            self.view = QWebEngineView(self)
            self.page = QWebEnginePage(profile, self.view)
            self.view.setPage(self.page)
            self.page.windowCloseRequested.connect(self.close)
            box.addWidget(self.view)

    class _ChatPage(QWebEnginePage):
        def __init__(self, profile, owner):
            super().__init__(profile, owner)
            self._owner = owner
            self._popups = []

        def createWindow(self, _win_type):
            dlg = _PopupDialog(self._owner, self.profile())
            self._popups.append(dlg)
            dlg.show()
            return dlg.page

    class WebChatWindow(QDialog):
        reply_ready = pyqtSignal(str, str)
        status_changed = pyqtSignal(str)
        failed = pyqtSignal(str)

        def __init__(self, owner=None, initial_site=None, initial_url=""):
            super().__init__(owner)
            self.setWindowTitle("Веб-чат ИИ — Матрёшка Офис")
            self.resize(1060, 780)
            self._profiles = {}
            self._site_id = initial_site or DEFAULT_SITE
            self._custom_url = initial_url or ""
            self._pending_prompt = None
            self._asking = False
            self._t0 = 0.0
            self._t_change = 0.0
            self._prev_text = ""
            self._same_ticks = 0
            self._timeout_sec = 180
            self._hang_sec = 90
            self._ready_url = ""

            root = QVBoxLayout(self)
            root.setContentsMargins(6, 6, 6, 6)
            root.setSpacing(6)

            bar = QHBoxLayout()
            self.site_box = QComboBox()
            for item in SITES:
                self.site_box.addItem(item["name"], item["id"])
            idx = self.site_box.findData(self._site_id)
            self.site_box.setCurrentIndex(max(0, idx))
            self.site_box.currentIndexChanged.connect(self._on_site_changed)
            bar.addWidget(self.site_box)

            self.url_edit = QLineEdit()
            self.url_edit.setPlaceholderText("Адрес веб-чата (например, https://gemini.google.com/app)")
            self.url_edit.returnPressed.connect(self._navigate_edit)
            bar.addWidget(self.url_edit, 1)

            self.go_btn = QPushButton("Перейти")
            self.go_btn.clicked.connect(self._navigate_edit)
            bar.addWidget(self.go_btn)

            self.reload_btn = QPushButton("Обновить")
            self.reload_btn.clicked.connect(lambda: self.view.reload())
            bar.addWidget(self.reload_btn)

            self.new_chat_btn = QPushButton("Новый чат")
            self.new_chat_btn.clicked.connect(self.open_fresh)
            bar.addWidget(self.new_chat_btn)

            self.grab_btn = QPushButton("Забрать JSON")
            self.grab_btn.setToolTip("Забрать последний ответ или выделенный текст и применить к документу")
            self.grab_btn.clicked.connect(self.grab_reply)
            bar.addWidget(self.grab_btn)

            self.stop_btn = QPushButton("Стоп")
            self.stop_btn.clicked.connect(self.stop_task)
            bar.addWidget(self.stop_btn)
            root.addLayout(bar)

            self.view = QWebEngineView(self)
            root.addWidget(self.view, 1)

            self.status_label = QLabel("Войдите в выбранный веб-чат при необходимости — сессия сохранится локально.")
            root.addWidget(self.status_label)

            self._poll_timer = QTimer(self)
            self._poll_timer.setInterval(700)
            self._poll_timer.timeout.connect(self._poll_once)

            self.switch_site(self._site_id, custom_url=self._custom_url, force_load=True)

        def _profile_for(self, sid):
            if sid not in self._profiles:
                storage = profile_dir(sid)
                prof = QWebEngineProfile("matryoshka-webchat-" + sid, self)
                prof.setPersistentStoragePath(storage)
                prof.setCachePath(os.path.join(storage, "cache"))
                prof.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
                prof.setHttpUserAgent(_user_agent())
                self._profiles[sid] = prof
            return self._profiles[sid]

        def _attach_page(self, sid):
            prof = self._profile_for(sid)
            page = _ChatPage(prof, self)
            s = page.settings()
            s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
            s.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
            s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
            page.loadFinished.connect(self._on_loaded)
            page.urlChanged.connect(lambda u: self.url_edit.setText(u.toString()))
            self.view.setPage(page)

        def switch_site(self, sid, custom_url="", force_load=False):
            sid = sid or DEFAULT_SITE
            changed = (sid != self._site_id) or (self.view.page() is None) or force_load
            self._site_id = sid
            if custom_url:
                self._custom_url = custom_url
            idx = self.site_box.findData(sid)
            if idx >= 0 and self.site_box.currentIndex() != idx:
                self.site_box.blockSignals(True)
                self.site_box.setCurrentIndex(idx)
                self.site_box.blockSignals(False)
            site = site_by_id(sid)
            target = (custom_url or self._custom_url) if sid == "custom" else site["url"]
            if changed:
                self._attach_page(sid)
                if target:
                    self.url_edit.setText(target)
                    self.view.setUrl(QUrl(target))
                    self._set_status("Открываю %s…" % site["name"])

        def _on_site_changed(self):
            sid = self.site_box.currentData()
            self.switch_site(sid, custom_url=self.url_edit.text().strip() if sid == "custom" else "", force_load=True)

        def _navigate_edit(self):
            url = self.url_edit.text().strip()
            if not url:
                return
            if "://" not in url:
                url = "https://" + url
            if self._site_id == "custom":
                self._custom_url = url
            self.view.setUrl(QUrl(url))

        def open_fresh(self):
            site = site_by_id(self._site_id)
            target = self._custom_url if self._site_id == "custom" else site["url"]
            if target:
                self.view.setUrl(QUrl(target))
                self._set_status("Новый диалог в %s…" % site["name"])

        def _set_status(self, text):
            self.status_label.setText(text)
            self.status_changed.emit(text)

        def _on_loaded(self, ok):
            self._ready_url = self.view.url().toString()
            site = site_by_id(self._site_id)
            if ok:
                self._set_status("Открыт %s. Можно войти в аккаунт или отправить задачу." % site["name"])
                self.view.page().runJavaScript(CAPTURE_JS)
                if self._pending_prompt is not None:
                    prompt = self._pending_prompt
                    self._pending_prompt = None
                    QTimer.singleShot(1200, lambda p=prompt: self._dispatch_prompt(p))
            else:
                self._set_status("Не удалось загрузить %s." % site["name"])
                if self._pending_prompt is not None:
                    self._pending_prompt = None
                    self._asking = False
                    self.failed.emit("Не удалось загрузить веб-чат %s." % site["name"])

        def ask_webchat(self, prompt, site_id=None, custom_url="", timeout_sec=180):
            sid = site_id or self._site_id or DEFAULT_SITE
            self._timeout_sec = max(30, int(timeout_sec or 180))
            self._asking = True
            self._prev_text = ""
            self._same_ticks = 0
            need_switch = (sid != self._site_id) or not self._ready_url
            if sid == "custom" and custom_url and custom_url != self._custom_url:
                need_switch = True
            self.show()
            self.raise_()
            if need_switch:
                self._pending_prompt = prompt
                self.switch_site(sid, custom_url=custom_url, force_load=True)
                return
            self._dispatch_prompt(prompt)

        def _dispatch_prompt(self, prompt):
            if not self._asking:
                return
            site = site_by_id(self._site_id)
            self._set_status("Отправляю запрос в %s…" % site["name"])
            js = (
                CAPTURE_JS
                + "\nwindow.__pp.acceptGuest();"
                + "\nwindow.__pp.mark(" + json.dumps(prompt, ensure_ascii=False) + ");"
                + "\nwindow.__pp.send(" + json.dumps(prompt, ensure_ascii=False) + ");"
            )
            self.view.page().runJavaScript(js, self._after_send)

        def _after_send(self, res):
            if not self._asking:
                return
            site = site_by_id(self._site_id)
            if res == "noinput":
                self._asking = False
                self._poll_timer.stop()
                self.show()
                self.raise_()
                self.failed.emit(
                    "Веб-чат %s: поле ввода не найдено. Войдите в аккаунт в открытом окне веб-чата и повторите запрос."
                    % site["name"]
                )
                return
            self._t0 = time.monotonic()
            self._t_change = self._t0
            self._prev_text = ""
            self._same_ticks = 0
            self._set_status("Жду JSON-ответ от %s…" % site["name"])
            self._poll_timer.start()

        def _poll_once(self):
            if not self._asking:
                self._poll_timer.stop()
                return
            now = time.monotonic()
            site = site_by_id(self._site_id)
            if now - self._t0 > self._timeout_sec:
                self._poll_timer.stop()
                self._asking = False
                self.failed.emit("Веб-чат %s: не дождались ответа за %d с." % (site["name"], self._timeout_sec))
                return
            if now - self._t_change > self._hang_sec:
                self._poll_timer.stop()
                self._asking = False
                self.failed.emit("Веб-чат %s: ответ не меняется уже %d с." % (site["name"], self._hang_sec))
                return
            self.view.page().runJavaScript("window.__pp ? window.__pp.poll() : ''", self._on_poll)

        def _on_poll(self, raw):
            if not self._asking or not raw:
                return
            try:
                info = json.loads(raw)
            except Exception:
                return
            text = info.get("text") or ""
            busy = bool(info.get("busy"))
            method = info.get("method") or ""
            newer = info.get("newer")
            elapsed = time.monotonic() - self._t0
            good = (
                ("{" in text or "}" in text)
                and (method.startswith("selector") or elapsed > 20)
                and (newer is not False or method == "selector:newcode" or elapsed > 15)
            )
            if text and not busy and good and text == self._prev_text:
                self._same_ticks += 1
                if self._same_ticks >= 2:
                    self._poll_timer.stop()
                    self._asking = False
                    site = site_by_id(self._site_id)
                    self._set_status("Ответ получен от %s." % site["name"])
                    self.reply_ready.emit(extract_json_reply(text), site["name"])
                    return
            else:
                self._same_ticks = 0
            if text != self._prev_text or busy:
                self._t_change = time.monotonic()
            self._prev_text = text

        def grab_reply(self):
            site = site_by_id(self._site_id)
            js = CAPTURE_JS + "\nwindow.__pp.grab();"

            def _got(raw):
                try:
                    info = json.loads(raw or "{}")
                except Exception:
                    info = {}
                text = (info.get("text") or "").strip()
                if not text:
                    self._set_status("В веб-чате %s пока нет ответа для захвата." % site["name"])
                    return
                self._set_status("Забран ответ из %s." % site["name"])
                self.reply_ready.emit(extract_json_reply(text), site["name"])

            self.view.page().runJavaScript(js, _got)

        def stop_task(self):
            self._pending_prompt = None
            was = self._asking
            self._asking = False
            self._poll_timer.stop()
            try:
                self.view.page().runJavaScript("window.__pp && window.__pp.stop()")
            except Exception:
                pass
            if was:
                self._set_status("Запрос в веб-чат остановлен.")
                self.failed.emit("Запрос в веб-чат остановлен.")

        def closeEvent(self, event):
            self.stop_task()
            event.ignore()
            self.hide()

    return WebChatWindow(parent, site_id, custom_url)
