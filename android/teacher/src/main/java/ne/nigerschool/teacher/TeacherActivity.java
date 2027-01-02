package ne.nigerschool.teacher;

import android.app.Activity;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.net.URI;
import java.util.Collections;

public final class TeacherActivity extends Activity {
    WebView web;
    String current;
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        String last=getPreferences(0).getString("origin","");
        if (last.isEmpty()) setup(); else open(last);
    }

    String tr(String fr,String en,String ha){
        String lang=java.util.Locale.getDefault().getLanguage();
        return lang.equals("ha")?ha:lang.equals("en")?en:fr;
    }
    void setup() {
        current=null;
        LinearLayout view=new LinearLayout(this);
        view.setOrientation(LinearLayout.VERTICAL);
        view.setGravity(Gravity.CENTER_VERTICAL);
        int pad=(int)(22*getResources().getDisplayMetrics().density);
        view.setPadding(pad,pad,pad,pad);
        TextView title=new TextView(this);
        title.setText("NigerSCHOOL\n"+tr("Enseignants","Teachers","Malamai"));
        title.setTextSize(32);
        title.setTextColor(Color.rgb(16,81,77));
        view.addView(title);
        TextView help=new TextView(this);
        help.setText(tr("Saisissez l’adresse HTTPS fournie par votre école.","Enter the HTTPS address from your school.","Shigar da adireshin HTTPS na makaranta."));
        view.addView(help);
        EditText host=new EditText(this);
        host.setHint("https://…");
        host.setSingleLine(true);
        view.addView(host);
        Button start=new Button(this);
        start.setText(tr("Ouvrir mon espace","Open workspace","Buɗe shafina"));
        start.setOnClickListener(v -> {
            try {
                URI uri=URI.create(host.getText().toString().trim());
                if (!"https".equals(uri.getScheme()) || uri.getHost()==null || uri.getUserInfo()!=null
                    || uri.getRawQuery()!=null || uri.getRawFragment()!=null || !uri.getPath().matches("/?")
                    || uri.getPort()>65535 || uri.getPort()==0) throw new IllegalArgumentException();
                String origin="https://"+uri.getRawAuthority().toLowerCase(java.util.Locale.ROOT);
                if(uri.getPort()==443) origin=origin.substring(0,origin.length()-4);
                getPreferences(0).edit().putString("origin",origin).apply();
                open(origin);
            } catch(IllegalArgumentException e) { host.setError(tr("Adresse HTTPS sans chemin requise","Enter an HTTPS origin without a path","Shigar da HTTPS ba tare da ƙarin hanya ba")); }
        });
        view.addView(start);
        setContentView(view);
    }

    void open(String origin) {
        current=origin;
        web=new WebView(this);
        web.addJavascriptInterface(new TeacherQueue(this,origin),"TeacherJobs");
        WebSettings s=web.getSettings();
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setDomStorageEnabled(true);
        s.setJavaScriptEnabled(true);
        s.setUserAgentString(s.getUserAgentString()+" NigerSchoolTeacher/1");
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest request) {
                return true;
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest req) {
                Uri uri=req.getUrl();
                String path=uri.getEncodedPath();
                if(origin.equals(uri.getScheme()+"://"+uri.getEncodedAuthority()) && path!=null) {
                    if(path.matches("/api/v1/(auth/(login|logout)|teacher/(snapshot|outbox))")) return null;
                    if(path.matches("/teacher/(index[.]html|assets/[a-zA-Z0-9_-]+[.](css|js))")) {
                        String type=path.endsWith(".js")?"text/javascript":path.endsWith(".css")?"text/css":"text/html";
                        try {
                            return new WebResourceResponse(type,"UTF-8",200,"OK",
                                Collections.singletonMap("Content-Security-Policy",
                                "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src data:; connect-src 'self'; form-action 'none'; base-uri 'none'"),
                                getAssets().open(path.substring(1)));
                        } catch(java.io.IOException ignored) {}
                    }
                }
                return new WebResourceResponse("text/plain","UTF-8",403,"Denied",Collections.emptyMap(),null);
            }
        });
        setContentView(web);
        web.setPadding(0,0,0,0);
        web.setOnApplyWindowInsetsListener((v,insets)->{
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                         insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        web.loadUrl(origin+"/teacher/index.html");
    }

    void closeWeb() {
        if(web!=null) {
            ((ViewGroup)web.getParent()).removeView(web);
            web.destroy();
            web=null;
        }
    }
    @Override protected void onStop() {
        closeWeb();
        super.onStop();
    }
    @Override protected void onStart() {
        super.onStart();
        if(current!=null && web==null) open(current);
    }
    @Override public void onBackPressed() {
        if(web==null){ super.onBackPressed(); return; }
        new android.app.AlertDialog.Builder(this).setMessage(tr("Quitter cet espace ? Les champs non enregistrés seront perdus.","Leave this workspace? Unsaved changes will be lost.","A fita? Za a rasa abin da ba a ajiye ba."))
            .setPositiveButton(tr("Changer de serveur","Change server","Sauya uwar garke"),(dialog,which)->{
                new TeacherQueue(this,current).clear();closeWeb();getPreferences(0).edit().remove("origin").apply();setup();
            }).setNegativeButton(tr("Annuler","Cancel","Soke"),null).show();
    }
}
