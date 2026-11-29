package local.gw7.webviewtest;

import android.app.Activity;
import android.content.pm.PackageInfo;
import android.graphics.Color;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.ValueCallback;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Regular application UID: creating WebView from root/system UID is prohibited. */
public final class MainActivity extends Activity {
    private TextView status;
    private WebView web;
    private static final String TAG = "WVTEST";
    private static final String LOCAL_ORIGIN = "https://wvtest.invalid/";
    private static final String HTML = "<!doctype html><html><head>"
        + "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        + "<style>body{background:#101820;color:white;font:16px sans-serif;margin:12px}"
        + "button,input{font:inherit;max-width:90%}#box{height:42px;background:#3acb9d;border-radius:9px}"
        + "canvas{border:1px solid #fff}</style></head><body>"
        + "<h3>Offline WebView</h3><div id='box'></div><p id='js'>JS pending</p>"
        + "<canvas id='c' width='100' height='40'></canvas><p><input placeholder='Test keyboard'></p>"
        + "<button onclick='this.textContent=\"Tap OK\"'>Tap test</button>"
        + "<script>let c=document.getElementById('c').getContext('2d');"
        + "c.fillStyle='#3acb9d';c.fillRect(0,0,100,40);"
        + "document.getElementById('js').textContent='JS + Canvas OK';"
        + "window.wvResult=(c.getImageData(0,0,1,1).data[1]===203)?'PASS':'FAIL';"
        + "</script></body></html>";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setPadding(dp(24), dp(20), dp(24), dp(16));
        layout.setBackgroundColor(Color.BLACK);
        status = new TextView(this);
        status.setTextColor(Color.WHITE);
        status.setTextSize(10);
        layout.addView(status, new LinearLayout.LayoutParams(-1, -2));
        LinearLayout controls = new LinearLayout(this);
        Button offline = new Button(this);
        offline.setText("Offline");
        offline.setTextSize(11);
        Button https = new Button(this);
        https.setText("HTTPS");
        https.setTextSize(11);
        controls.addView(offline, new LinearLayout.LayoutParams(0, dp(38), 1));
        controls.addView(https, new LinearLayout.LayoutParams(0, dp(38), 1));
        layout.addView(controls);
        setContentView(layout);
        try {
            PackageInfo provider = WebView.getCurrentWebViewPackage();
            String identity = provider == null ? "provider=null" : provider.packageName + " " + provider.versionName;
            say("PROVIDER " + identity);
            web = new WebView(this);
            web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setDomStorageEnabled(true);
            web.setWebViewClient(new WebViewClient() {
                @Override public void onPageFinished(WebView view, String url) {
                    if (url.startsWith(LOCAL_ORIGIN)) {
                        view.evaluateJavascript("window.wvResult || 'FAIL'", new ValueCallback<String>() {
                            @Override public void onReceiveValue(String value) {
                                boolean pass = "\"PASS\"".equals(value);
                                say("OFFLINE_JS_CANVAS " + (pass ? "PASS" : "FAIL " + value));
                            }
                        });
                    } else {
                        say("HTTPS_PAGE_FINISHED " + url + " (check page visually)");
                    }
                }
                @Override public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError error) {
                    if (req.isForMainFrame()) say("PAGE_ERROR " + error.getErrorCode() + " " + error.getDescription());
                }
                @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                    say("RENDERER_GONE crash=" + detail.didCrash());
                    ((LinearLayout) view.getParent()).removeView(view);
                    view.destroy();
                    web = null;
                    return true;
                }
            });
            layout.addView(web, new LinearLayout.LayoutParams(-1, 0, 1));
            offline.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) { loadOffline(); }
            });
            https.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) {
                    if (web != null) {
                        say("HTTPS_LOADING https://example.com/");
                        web.loadUrl("https://example.com/");
                    }
                }
            });
            loadOffline();
        } catch (Throwable error) {
            Log.e(TAG, "WEBVIEW_CREATE_FAIL", error);
            status.setText("FAIL: " + error.getClass().getSimpleName() + "\n" + error.getMessage());
            offline.setEnabled(false);
            https.setEnabled(false);
        }
    }

    private int dp(int n) { return (int) (n * getResources().getDisplayMetrics().density + 0.5f); }
    private void say(String text) { Log.i(TAG, text); status.setText(text); }
    private void loadOffline() {
        if (web != null) {
            say("OFFLINE_LOADING (no network request)");
            web.loadDataWithBaseURL(LOCAL_ORIGIN, HTML, "text/html", "UTF-8", null);
        }
    }
    @Override protected void onDestroy() {
        if (web != null) {
            ((LinearLayout) web.getParent()).removeView(web);
            web.destroy();
        }
        super.onDestroy();
    }
}
