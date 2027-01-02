package ne.nigerschool.parents

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import androidx.compose.foundation.*
import androidx.compose.ui.semantics.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.SecureFlagPolicy
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream

internal fun pageOf(context:Context,bytes:ByteArray,index:Int):Pair<Bitmap,Int> {
    if(!String(bytes.take(5).toByteArray(),Charsets.US_ASCII).startsWith("%PDF-")) {
        val bounds=BitmapFactory.Options().apply { inJustDecodeBounds=true }
        BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
        require(bounds.outHeight>0 && bounds.outWidth>0 && bounds.outHeight.toLong()*bounds.outWidth<=12000000)
        return checkNotNull(BitmapFactory.decodeByteArray(bytes,0,bytes.size)) to 1
    }
    // PdfRenderer exige un descripteur repositionnable. Supprimer le nom avant toute écriture.
    val file=File.createTempFile("page",null,context.cacheDir)
    FileOutputStream(file).use { stream ->
        val fd=ParcelFileDescriptor.open(file,ParcelFileDescriptor.MODE_READ_ONLY)
        fd.use {
            check(file.delete())
            stream.write(bytes)
            PdfRenderer(fd).use { pdf ->
                pdf.openPage(index).use { page ->
                    val scale=1800f/maxOf(page.width,page.height)
                    val bitmap=Bitmap.createBitmap((page.width*scale).toInt().coerceAtLeast(1),
                        (page.height*scale).toInt().coerceAtLeast(1),Bitmap.Config.ARGB_8888)
                    bitmap.eraseColor(Color.WHITE)
                    page.render(bitmap,null,null,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                    return bitmap to pdf.pageCount
                }
            }
        }
    }
}

@Composable
fun Reader(bytes:ByteArray,close:()->Unit) {
    val context=LocalContext.current
    var page by remember(bytes) { mutableIntStateOf(0) }
    var zoom by remember(bytes) { mutableStateOf(false) }
    Dialog(onDismissRequest=close,properties=DialogProperties(usePlatformDefaultWidth=false,securePolicy=SecureFlagPolicy.SecureOn)) {
        Surface(Modifier.fillMaxSize()) {
            Column(Modifier.safeDrawingPadding().padding(8.dp)) {
                val result by produceState<Result<Pair<Bitmap,Int>>?>(null,page,bytes) {
                    value=null
                    value=withContext(Dispatchers.IO){runCatching { pageOf(context,bytes,page) }}
                }
                val image=result?.getOrNull()
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(4.dp)) {
                    TextButton(onClick=close){Text(t("Fermer","Close","Rufe"))}
                    FilledTonalButton(contentPadding=PaddingValues(8.dp),modifier=Modifier.widthIn(min=48.dp).semantics { contentDescription = if(zoom) t("Réduire","Zoom out","Rage girma") else t("Agrandir","Zoom in","Ƙara girma") },onClick={zoom=!zoom}){Text(if(zoom)"−" else "+")}
                    FilledTonalButton(contentPadding=PaddingValues(8.dp),modifier=Modifier.widthIn(min=48.dp).semantics { contentDescription = t("Page précédente","Previous page","Shafin baya") },enabled=page>0 && image!=null,onClick={page--}){Text("‹")}
                    FilledTonalButton(contentPadding=PaddingValues(8.dp),modifier=Modifier.widthIn(min=48.dp).semantics { contentDescription = t("Page suivante","Next page","Shafi na gaba") },enabled=image!=null && page+1<image.second,onClick={page++}){Text("›")}
                }
                if(result==null) LinearProgressIndicator()
                else if(image==null) Text(t("Document illisible","Cannot open file","Ba a iya buɗewa"))
                else {
                    Text("${page+1} / ${image.second}")
                    BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
                        val width=if(zoom)maxWidth*2 else maxWidth
                        key(page) {
                            Box(Modifier.horizontalScroll(rememberScrollState()).verticalScroll(rememberScrollState())) {
                                Image(image.first.asImageBitmap(),t("Document","Document","Takarda"),
                                    Modifier.width(width).aspectRatio(image.first.width.toFloat()/image.first.height))
                            }
                        }
                    }
                }
            }
        }
    }
}
