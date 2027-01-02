package ne.nigerschool.teacher;

import android.app.job.*;
import android.content.*;
import android.security.keystore.*;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import java.security.KeyStore;
import org.json.*;
import static java.nio.charset.StandardCharsets.UTF_8;

public final class TeacherQueue {
    static final int ID=103;
    private static final String KEY="teacher-background";
    final Context context;
    final String origin;
    final SharedPreferences store;

    TeacherQueue(Context c,String server){
        context=c;
        origin=server;
        store=c.getSharedPreferences(KEY,0);
    }
    private SecretKey key() throws Exception {
        KeyStore keys=KeyStore.getInstance("AndroidKeyStore");
        keys.load(null);
        if(keys.containsAlias(KEY))return (SecretKey)keys.getKey(KEY,null);
        KeyGenerator generator=KeyGenerator.getInstance("AES","AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(KEY,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes("GCM").setEncryptionPaddings("NoPadding").build());
        return generator.generateKey();
    }
    JSONObject read() throws Exception {
        String raw=store.getString("sealed",null);
        if(raw==null)return new JSONObject();
        String[] parts=raw.split(":");
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(parts[0],0)));
        return new JSONObject(new String(cipher.doFinal(Base64.decode(parts[1],0)),UTF_8));
    }
    void save(JSONObject data) throws Exception {
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE,key());
        String raw=Base64.encodeToString(cipher.getIV(),2)+":"+Base64.encodeToString(cipher.doFinal(data.toString().getBytes(UTF_8)),2);
        if(!store.edit().putString("sealed",raw).commit())throw new java.io.IOException();
    }
    @JavascriptInterface public boolean active(String account){
        synchronized(TeacherQueue.class){
            try{
                JSONObject d=read();
                return origin.equals(d.optString("server"))&&account.equals(d.optString("account"));
            }catch(Exception e){return false;}
        }
    }
    @JavascriptInterface public boolean enable(String account,String access,String refresh,String lang){
        synchronized(TeacherQueue.class){
            try{
                save(new JSONObject().put("server",origin).put("account",account).put("access",access)
                    .put("refresh",refresh).put("lang",lang).put("items",new JSONArray()));
                if(android.os.Build.VERSION.SDK_INT>=33 && context instanceof TeacherActivity &&
                   context.checkSelfPermission("android.permission.POST_NOTIFICATIONS")!=0){
                    TeacherActivity a=(TeacherActivity)context;
                    a.runOnUiThread(()->a.requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"},ID));
                }
                return true;
            }catch(Exception e){clear();return false;}
        }
    }
    @JavascriptInterface public boolean update(String account,String actions,String lang){
        synchronized(TeacherQueue.class){
            if(!active(account))return false;
            try{
                JSONArray items=new JSONArray(actions);
                save(read().put("items",items).put("lang",lang));
                JobScheduler scheduler=context.getSystemService(JobScheduler.class);
                if(items.length()==0)scheduler.cancel(ID);
                else if(scheduler.schedule(new JobInfo.Builder(ID,new ComponentName(context,TeacherSync.class))
                    .setPersisted(true).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setMinimumLatency(30000).build())!=JobScheduler.RESULT_SUCCESS)throw new java.io.IOException();
                return true;
            }catch(Exception e){clear();return false;}
        }
    }
    @JavascriptInterface public void clear(){
        synchronized(TeacherQueue.class){
            store.edit().clear().commit();
            context.getSystemService(JobScheduler.class).cancel(ID);
        }
    }
}
