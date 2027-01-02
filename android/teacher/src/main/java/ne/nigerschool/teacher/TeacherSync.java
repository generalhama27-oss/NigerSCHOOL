package ne.nigerschool.teacher;

import android.app.*;
import android.app.job.*;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;
import java.io.*;
import static java.nio.charset.StandardCharsets.UTF_8;

public final class TeacherSync extends JobService {
    interface Transport { JSONObject post(String url,String bearer,JSONObject body) throws Exception; }
    static JSONObject send(String url,String bearer,JSONObject body)throws Exception{
        HttpsURLConnection c=(HttpsURLConnection)new URL(url).openConnection();
        try{
            c.setInstanceFollowRedirects(false);
            c.setConnectTimeout(12000);
            c.setReadTimeout(15000);
            c.setRequestMethod("POST");
            c.setDoOutput(true);
            c.setRequestProperty("Content-Type","application/json");
            if(bearer!=null)c.setRequestProperty("Authorization","Bearer "+bearer);
            try(OutputStream os=c.getOutputStream()){os.write(body.toString().getBytes(UTF_8));}
            int status=c.getResponseCode();
            if(status>=500||status==429)throw new IOException();
            if(status!=200)return new JSONObject().put("error",status);
            try(BufferedReader r=new BufferedReader(new InputStreamReader(c.getInputStream(),UTF_8))){
                StringBuilder s=new StringBuilder();
                for(String line;(line=r.readLine())!=null;)s.append(line);
                return new JSONObject(s.toString());
            }
        }finally{c.disconnect();}
    }

    // A foreground edit replaces the sealed record. Never overwrite that newer version.
    static int drain(TeacherQueue q,Transport transport)throws Exception{
        while(!Thread.currentThread().isInterrupted()){
            JSONObject d;
            String version;
            synchronized(TeacherQueue.class){
                d=q.read();
                version=q.store.getString("sealed","");
            }
            JSONArray items=d.optJSONArray("items");
            if(items==null||items.length()==0)return 0;
            String base=d.getString("server")+"/api/v1/";
            JSONObject reply=transport.post(base+"teacher/outbox",d.getString("access"),items.getJSONObject(0));
            if(reply.optInt("error")==401 && !d.optString("refresh").isEmpty()){
                // Consume before sending. A lost refresh response requires signing in again.
                String token=d.getString("refresh");
                synchronized(TeacherQueue.class){
                    if(!version.equals(q.store.getString("sealed","")))return -1;
                    q.save(d.put("refresh",""));
                    version=q.store.getString("sealed","");
                }
                JSONObject next=transport.post(base+"auth/refresh",null,new JSONObject().put("refresh_token",token));
                if(next.has("error")||next.optBoolean("must_change_password"))return 1;
                d.put("access",next.getString("access_token")).put("refresh",next.getString("refresh_token"));
            }else if("saved".equals(reply.optString("status"))||"duplicate".equals(reply.optString("status"))){
                items.remove(0);
            }else return 1;
            synchronized(TeacherQueue.class){
                if(!version.equals(q.store.getString("sealed","")))return -1;
                q.save(d);
            }
        }
        throw new InterruptedException();
    }
    Thread worker;
    @Override public boolean onStartJob(JobParameters params){
        worker=new Thread(()->{
            boolean retry=false;
            try{
                TeacherQueue q=new TeacherQueue(this,"");
                int result=drain(q,TeacherSync::send);
                if(result>=0){
                    String lang=q.read().optString("lang");
                    boolean en="en".equals(lang),ha="ha".equals(lang);
                    String text=result==0?(en?"Entries sent":ha?"An aika bayanai":"Saisies envoyées"):
                        (en?"Sign in to check pending entries":ha?"Sake shiga don duba bayanai":"Reconnectez-vous pour vérifier vos saisies");
                    NotificationManager n=getSystemService(NotificationManager.class);
                    n.createNotificationChannel(new NotificationChannel("sync","NigerSCHOOL",NotificationManager.IMPORTANCE_DEFAULT));
                    if(n.areNotificationsEnabled())n.notify(103,new Notification.Builder(this,"sync")
                        .setSmallIcon(android.R.drawable.stat_notify_sync).setContentTitle("NigerSCHOOL").setContentText(text)
                        .setContentIntent(PendingIntent.getActivity(this,0,new android.content.Intent(this,TeacherActivity.class),
                            PendingIntent.FLAG_IMMUTABLE)).setAutoCancel(true).build());
                }
            }catch(Exception e){retry=true;}
            if(!Thread.currentThread().isInterrupted())jobFinished(params,retry);
        });
        worker.start();
        return true;
    }
    @Override public boolean onStopJob(JobParameters params){
        if(worker!=null)worker.interrupt();
        return true;
    }
}
