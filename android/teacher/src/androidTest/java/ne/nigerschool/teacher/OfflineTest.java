package ne.nigerschool.teacher;

import androidx.test.core.app.ActivityScenario;
import org.junit.Test;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import static org.junit.Assert.*;

public class OfflineTest {
    private String js(ActivityScenario<TeacherActivity> scenario,String script) throws Exception {
        CountDownLatch done=new CountDownLatch(1);
        AtomicReference<String> result=new AtomicReference<>();
        scenario.onActivity(a->a.web.evaluateJavascript(script,s->{result.set(s);done.countDown();}));
        assertTrue(done.await(6,TimeUnit.SECONDS));
        return result.get();
    }

    private void expect(ActivityScenario<TeacherActivity> scenario,String condition) throws Exception {
        for(int i=0;i<100;i++){
            if("true".equals(js(scenario,"Boolean("+condition+")"))) return;
            Thread.sleep(200);
        }
        fail(condition+" / "+js(scenario,"document.body.innerText.slice(0,300)"));
    }

    @Test public void encryptedQueueSurvivesRestart() throws Exception {
        for(String id:new String[]{"DEMO-A","DEMO-B"}) {
            String origin="https://"+id.toLowerCase(java.util.Locale.ROOT)+".test";
            try(ActivityScenario<TeacherActivity> scenario=ActivityScenario.launch(TeacherActivity.class)) {
                for(int pass=0;pass<2;pass++) {
                    scenario.onActivity(a->{a.closeWeb();a.open(origin);});
                    expect(scenario,"document.querySelector('#local')");
                    // Le test simule uniquement la première authentification et le chargement du cours.
                    String login="window.fill=(k,v)=>{const el=document.querySelector('[name='+k+']');"+
                        "Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,v);"+
                        "el.dispatchEvent(new Event('input',{bubbles:true}))};"+
                        "fill('username','teacher');fill('secret','secret-local-test');";
                    if(pass==0) {
                        js(scenario,"localStorage.clear();window.fetch=async path=>path.endsWith('/outbox')?Promise.reject(new TypeError()):({ok:true,status:200,json:async()=>"+
                            "path.endsWith('/login')?{roles:['teacher'],access_token:'fake'}:"+
                            "{account:'teacher',school:'"+id+"',name:'Prof',lessons:[{id:'l',group:'4e A',subject:'Maths',"+
                            "slots:[{id:'s',start:'08:00',day:1}],pupils:[{id:'p',name:'Eleve'}]}]}});"+
                            login+"fill('password','test');document.querySelector('.login button').disabled=false;");
                        js(scenario,"document.querySelector('.login').requestSubmit()");
                        expect(scenario,"document.querySelector('.commit:enabled')");
                        js(scenario,"document.querySelector('.commit').click()");
                    } else {
                        js(scenario,login);
                        js(scenario,"document.querySelector('#local').click()");
                    }
                    expect(scenario,"document.body.innerText.includes('"+id+"') && document.body.innerText.includes('1 en attente')");
                    assertEquals("false",js(scenario,"JSON.stringify(localStorage).includes('Eleve')"));
                    scenario.onActivity(a->a.closeWeb());
                }
            }
        }
    }

    @Test public void encryptedBackgroundRetry() throws Exception {
        android.content.Context ctx=androidx.test.core.app.ApplicationProvider.getApplicationContext();
        for(String campus:new String[]{"demo-a","demo-b"}){
            String url="https://"+campus+".test";
            TeacherQueue q=new TeacherQueue(ctx,url);
            try{
                assertTrue(q.enable(campus,"expired","test-refresh","ha"));
                assertFalse(q.update("other","[]","fr"));
                assertTrue(q.update(campus,"[{\"id\":\"test-entry\"}]","ha"));
                assertNotNull(ctx.getSystemService(android.app.job.JobScheduler.class).getPendingJob(103));
                assertFalse(q.store.getAll().toString().contains("test-entry"));
                assertFalse(q.store.getAll().toString().contains("test-refresh"));
                TeacherQueue reopened=new TeacherQueue(ctx,url);
                try{
                    TeacherSync.drain(reopened,(path,token,data)->{throw new java.io.IOException();});
                    fail("retry");
                }catch(java.io.IOException expected){}
                assertEquals(1,reopened.read().getJSONArray("items").length());
                int result=TeacherSync.drain(reopened,(path,token,data)->{
                    assertTrue(path.startsWith(url+"/api/v1/"));
                    if(path.endsWith("/refresh")){
                        assertEquals("test-refresh",data.getString("refresh_token"));
                        return new org.json.JSONObject().put("access_token","new").put("refresh_token","rotated");
                    }
                    assertEquals("test-entry",data.getString("id"));
                    if("expired".equals(token))return new org.json.JSONObject().put("error",401);
                    assertEquals("new",token);
                    return new org.json.JSONObject().put("status","duplicate");
                });
                assertEquals(0,result);
                assertEquals(0,q.read().getJSONArray("items").length());
                assertEquals("rotated",q.read().getString("refresh"));
            }finally{q.clear();}
        }
    }
}
