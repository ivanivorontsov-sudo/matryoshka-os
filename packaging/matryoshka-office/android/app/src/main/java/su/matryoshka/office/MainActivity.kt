package su.matryoshka.office

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.io.File

class MainActivity : AppCompatActivity() {
    private lateinit var web: WebView
    private var pendingName = "документ.docx"

    private val openDoc = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) openUri(uri)
    }

    private val createDoc = registerForActivityResult(ActivityResultContracts.CreateDocument("*/*")) { uri ->
        if (uri != null) saveUri(uri)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(this))
        }
        web = WebView(this)
        setContentView(web)
        web.settings.javaScriptEnabled = true
        web.settings.allowFileAccess = true
        web.settings.domStorageEnabled = true
        web.addJavascriptInterface(Bridge(), "OfficeBridge")
        web.webViewClient = object : WebViewClient() {
            override fun onPageFinished(view: WebView?, url: String?) {
                val data = intent?.data
                if (intent?.action == Intent.ACTION_VIEW && data != null) {
                    intent = Intent(intent).setAction(Intent.ACTION_MAIN)
                    openUri(data)
                }
            }
        }
        web.loadUrl("file:///android_asset/www/index.html")
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val data = intent.data
        if (intent.action == Intent.ACTION_VIEW && data != null) {
            openUri(data)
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
            pendingName = if (name.isBlank()) "документ.docx" else name
            runOnUiThread { createDoc.launch(pendingName) }
        }
    }

    private fun cacheFile(name: String): File {
        val dir = File(cacheDir, "docs")
        dir.mkdirs()
        val safe = name.replace(Regex("[\\/]+"), "_")
        return File(dir, if (safe.isBlank()) "opened.bin" else safe)
    }

    private fun openUri(uri: Uri) {
        try {
            val name = queryName(uri) ?: "opened.bin"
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
            web.evaluateJavascript("Office.onSaved(" + JSONObject.quote(raw) + ")", null)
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
