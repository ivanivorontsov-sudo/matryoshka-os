package su.matryoshka.office

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.view.View
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.io.File

class MainActivity : AppCompatActivity() {
    private lateinit var web: WebView
    private lateinit var aiWeb: WebView
    private lateinit var aiPanel: LinearLayout
    private var pendingName = "Письмо.docx"
    private var lastUri: Uri? = null
    private var savedState: Bundle? = null
    private var aiCaptureJs = ""
    private var aiPendingPrompt: String? = null
    private var aiPolling = false
    private var aiPrevText = ""
    private var aiSameTicks = 0
    private var aiStartMs = 0L
    private val mainHandler = Handler(Looper.getMainLooper())

    private val openDoc = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            try {
                contentResolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                )
            } catch (_: SecurityException) {
            }
            openUri(uri)
        }
    }

    private val createDoc = registerForActivityResult(ActivityResultContracts.CreateDocument("*/*")) { uri ->
        if (uri != null) {
            try {
                contentResolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                )
            } catch (_: SecurityException) {
            }
            lastUri = uri
            saveUri(uri)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }
        savedState = savedInstanceState
        lastUri = savedInstanceState?.getString("lastUri")?.let { Uri.parse(it) }

        val root = FrameLayout(this)
        root.setBackgroundColor(0xFF4A1520.toInt())
        ViewCompat.setOnApplyWindowInsetsListener(root) { v, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars()
                    or WindowInsetsCompat.Type.displayCutout()
                    or WindowInsetsCompat.Type.ime()
            )
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }

        web = WebView(this)
        root.addView(web, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))

        aiPanel = LinearLayout(this)
        aiPanel.orientation = LinearLayout.VERTICAL
        aiPanel.visibility = View.GONE
        val bar = LinearLayout(this)
        bar.orientation = LinearLayout.HORIZONTAL
        bar.setBackgroundColor(0xFF4A1520.toInt())
        val pad = (8 * resources.displayMetrics.density).toInt()
        bar.setPadding(pad, pad, pad, pad)
        val backBtn = Button(this)
        backBtn.text = "К документу"
        backBtn.setOnClickListener {
            aiPolling = false
            aiPanel.visibility = View.GONE
        }
        val grabBtn = Button(this)
        grabBtn.text = "Забрать JSON"
        grabBtn.setOnClickListener { grabFromAiWeb() }
        bar.addView(backBtn)
        bar.addView(grabBtn)
        aiPanel.addView(bar, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))

        aiWeb = WebView(this)
        aiWeb.settings.javaScriptEnabled = true
        aiWeb.settings.domStorageEnabled = true
        aiWeb.settings.databaseEnabled = true
        aiWeb.settings.cacheMode = WebSettings.LOAD_DEFAULT
        aiWeb.settings.mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
        aiWeb.settings.javaScriptCanOpenWindowsAutomatically = true
        aiWeb.settings.userAgentString = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
        val cm = CookieManager.getInstance()
        cm.setAcceptCookie(true)
        cm.setAcceptThirdPartyCookies(aiWeb, true)
        aiWeb.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val u = request?.url?.toString() ?: return false
                if (u.startsWith("http://") || u.startsWith("https://")) {
                    return false
                }
                return true
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                if (aiCaptureJs.isNotBlank()) {
                    aiWeb.evaluateJavascript(aiCaptureJs, null)
                }
                val pending = aiPendingPrompt
                if (pending != null) {
                    aiPendingPrompt = null
                    mainHandler.postDelayed({ dispatchAiPrompt(pending) }, 1200)
                }
            }
        }
        aiPanel.addView(aiWeb, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        root.addView(aiPanel, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        setContentView(root)
        ViewCompat.requestApplyInsets(root)

        web.settings.javaScriptEnabled = true
        web.settings.allowFileAccess = true
        web.settings.domStorageEnabled = true
        web.addJavascriptInterface(Bridge(), "OfficeBridge")
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                if (savedState != null) {
                    savedState = null
                    return
                }
                val data = intent?.data
                if (intent?.action == Intent.ACTION_VIEW && data != null) {
                    intent = Intent(intent).setAction(Intent.ACTION_MAIN)
                    openUri(data)
                }
            }
        }
        web.loadUrl("file:///android_asset/www/index.html")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        lastUri?.let { outState.putString("lastUri", it.toString()) }
        web.saveState(outState)
    }

    override fun onRestoreInstanceState(savedInstanceState: Bundle) {
        super.onRestoreInstanceState(savedInstanceState)
        web.restoreState(savedInstanceState)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val data = intent.data
        if (intent.action == Intent.ACTION_VIEW && data != null) {
            openUri(data)
        }
    }

    private fun dispatchAiPrompt(prompt: String) {
        val js = aiCaptureJs + "\nwindow.__pp.acceptGuest();\nwindow.__pp.mark(" + JSONObject.quote(prompt) + ");\nwindow.__pp.send(" + JSONObject.quote(prompt) + ");"
        aiWeb.evaluateJavascript(js) { res ->
            if (res != null && res.contains("noinput")) {
                aiPolling = false
                web.evaluateJavascript("Office.onAiError(" + JSONObject.quote("Поле ввода не найдено. Войдите в аккаунт в открытом веб-чате и повторите.") + ")", null)
                return@evaluateJavascript
            }
            aiPolling = true
            aiPrevText = ""
            aiSameTicks = 0
            aiStartMs = System.currentTimeMillis()
            scheduleAiPoll()
        }
    }

    private fun scheduleAiPoll() {
        if (!aiPolling) return
        if (System.currentTimeMillis() - aiStartMs > 180000L) {
            aiPolling = false
            web.evaluateJavascript("Office.onAiError(" + JSONObject.quote("Веб-чат не ответил за 180 с.") + ")", null)
            return
        }
        mainHandler.postDelayed({
            if (!aiPolling) return@postDelayed
            aiWeb.evaluateJavascript("window.__pp ? window.__pp.poll() : ''") { raw ->
                if (!aiPolling) return@evaluateJavascript
                try {
                    val decoded = JSONObject("{\"v\":" + (raw ?: "\"\"") + "}").optString("v")
                    if (decoded.isNotBlank()) {
                        val info = JSONObject(decoded)
                        val text = info.optString("text")
                        val busy = info.optBoolean("busy")
                        val hasJson = text.contains("{") || text.contains("}")
                        if (text.isNotBlank() && !busy && hasJson && text == aiPrevText) {
                            aiSameTicks++
                            if (aiSameTicks >= 2) {
                                aiPolling = false
                                aiPanel.visibility = View.GONE
                                web.evaluateJavascript("Office.onAiReply(" + JSONObject.quote(text) + ")", null)
                                return@evaluateJavascript
                            }
                        } else {
                            aiSameTicks = 0
                        }
                        aiPrevText = text
                    }
                } catch (_: Exception) {
                }
                scheduleAiPoll()
            }
        }, 800)
    }

    private fun grabFromAiWeb() {
        val js = aiCaptureJs + "\nwindow.__pp ? window.__pp.grab() : ''"
        aiWeb.evaluateJavascript(js) { raw ->
            try {
                val decoded = JSONObject("{\"v\":" + (raw ?: "\"\"") + "}").optString("v")
                val info = JSONObject(decoded)
                val text = info.optString("text")
                aiPolling = false
                aiPanel.visibility = View.GONE
                if (text.isNotBlank()) {
                    web.evaluateJavascript("Office.onAiReply(" + JSONObject.quote(text) + ")", null)
                }
            } catch (_: Exception) {
                aiPanel.visibility = View.GONE
            }
        }
    }

    inner class Bridge {
        @JavascriptInterface
        fun call(method: String, payload: String): String {
            return Python.getInstance()
                .getModule("matryoshka_office.mobileapi")
                .callAttr("dispatch", method, payload)
                .toString()
        }

        @JavascriptInterface
        fun openWebChat(url: String, captureJs: String) {
            aiCaptureJs = captureJs
            runOnUiThread {
                aiPanel.visibility = View.VISIBLE
                if (url.isNotBlank() && aiWeb.url != url) {
                    aiWeb.loadUrl(url)
                }
            }
        }

        @JavascriptInterface
        fun webChatSend(url: String, prompt: String, captureJs: String) {
            aiCaptureJs = captureJs
            runOnUiThread {
                aiPanel.visibility = View.VISIBLE
                val current = aiWeb.url ?: ""
                if (url.isNotBlank() && !current.startsWith(url.substringBefore("?"))) {
                    aiPendingPrompt = prompt
                    aiWeb.loadUrl(url)
                } else {
                    dispatchAiPrompt(prompt)
                }
            }
        }

        @JavascriptInterface
        fun webChatGrab(captureJs: String) {
            aiCaptureJs = captureJs
            runOnUiThread { grabFromAiWeb() }
        }

        @JavascriptInterface
        fun pickOpen() {
            runOnUiThread {
                openDoc.launch(
                    arrayOf(
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                        "application/msword",
                        "application/vnd.ms-excel",
                        "application/vnd.ms-powerpoint",
                        "application/rtf",
                        "text/csv",
                        "*/*"
                    )
                )
            }
        }

        @JavascriptInterface
        fun pickSave(name: String) {
            pendingName = if (name.isBlank()) "Письмо.docx" else name
            runOnUiThread { createDoc.launch(pendingName) }
        }

        @JavascriptInterface
        fun autosave(): String {
            return try {
                val raw = Python.getInstance()
                    .getModule("matryoshka_office.mobileapi")
                    .callAttr("dispatch", "autosave", "{}")
                    .toString()
                val parsed = JSONObject(raw)
                if (!parsed.optBoolean("ok")) {
                    return raw
                }
                val data = parsed.optJSONObject("data") ?: JSONObject()
                val uri = lastUri
                if (uri != null && data.optBoolean("saved") && !data.optBoolean("draft")) {
                    val path = data.optString("path")
                    if (path.isNotBlank()) {
                        try {
                            writeUriSafely(uri, File(path).readBytes())
                        } catch (e: Exception) {
                            Python.getInstance()
                                .getModule("matryoshka_office.mobileapi")
                                .callAttr("dispatch", "mark_dirty", "{}")
                            throw e
                        }
                    }
                    data.put("name", queryName(uri) ?: pendingName)
                    parsed.put("data", data)
                    return parsed.toString()
                }
                raw
            } catch (e: Exception) {
                JSONObject().put("ok", false).put("error", e.message ?: "ошибка").toString()
            }
        }
    }

    private fun writeUriSafely(uri: Uri, bytes: ByteArray) {
        val backup = try {
            contentResolver.openInputStream(uri)?.use { it.readBytes() }
        } catch (_: Exception) {
            null
        }
        try {
            val output = contentResolver.openOutputStream(uri, "wt")
                ?: throw IllegalStateException("не удалось записать файл")
            output.use { it.write(bytes) }
        } catch (e: Exception) {
            if (backup != null) {
                try {
                    contentResolver.openOutputStream(uri, "wt")?.use { it.write(backup) }
                } catch (_: Exception) {
                }
            }
            throw e
        }
    }

    private fun cacheFile(name: String): File {
        val dir = File(cacheDir, "docs")
        dir.mkdirs()
        val safe = name.replace(Regex("[\\\\/]+"), "_")
        return File(dir, if (safe.isBlank()) "opened.bin" else safe)
    }

    private fun openUri(uri: Uri) {
        try {
            val name = queryName(uri) ?: "opened.bin"
            lastUri = uri
            pendingName = name
            val file = cacheFile(name)
            val input = contentResolver.openInputStream(uri)
                ?: throw IllegalStateException("не удалось прочитать файл")
            input.use { src -> file.outputStream().use { src.copyTo(it) } }
            val payload = JSONObject().put("path", file.absolutePath).toString()
            val raw = Python.getInstance()
                .getModule("matryoshka_office.mobileapi")
                .callAttr("dispatch", "open_file", payload)
                .toString()
            web.evaluateJavascript("Office.onOpened(" + JSONObject.quote(raw) + ")", null)
        } catch (e: Exception) {
            val err = JSONObject().put("ok", false).put("error", e.message ?: "ошибка").toString()
            web.evaluateJavascript("Office.onOpened(" + JSONObject.quote(err) + ")", null)
        }
    }

    private fun saveUri(uri: Uri) {
        try {
            val payload = JSONObject().put("suffix", pendingName).toString()
            val raw = Python.getInstance()
                .getModule("matryoshka_office.mobileapi")
                .callAttr("dispatch", "write_temp", payload)
                .toString()
            val parsed = JSONObject(raw)
            if (!parsed.optBoolean("ok")) {
                web.evaluateJavascript("Office.onSaved(" + JSONObject.quote(raw) + ")", null)
                return
            }
            val path = parsed.getJSONObject("data").getString("path")
            val output = contentResolver.openOutputStream(uri)
                ?: throw IllegalStateException("не удалось записать файл")
            output.use { dst -> File(path).inputStream().use { it.copyTo(dst) } }
            val marked = JSONObject(raw)
            marked.getJSONObject("data").put("path", path)
            web.evaluateJavascript("Office.onSaved(" + JSONObject.quote(marked.toString()) + ")", null)
        } catch (e: Exception) {
            val err = JSONObject().put("ok", false).put("error", e.message ?: "ошибка").toString()
            web.evaluateJavascript("Office.onSaved(" + JSONObject.quote(err) + ")", null)
        }
    }

    private fun queryName(uri: Uri): String? {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) {
                return it.getString(0)
            }
        }
        return uri.lastPathSegment
    }
}
