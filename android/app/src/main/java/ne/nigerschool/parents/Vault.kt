package ne.nigerschool.parents

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Un seul compte par installation. La clé n'est jamais exportée. */
class Vault(context: Context) {
    private val folder=File(context.noBackupFilesDir,"attachments")
    private val alias = "family.v1"
    private val file = AtomicFile(File(context.noBackupFilesDir, "family.cache"))
    private fun store() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    fun exists() = file.baseFile.exists()

    private fun generate(): SecretKey {
        val generator = KeyGenerator.getInstance("AES", "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(alias,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build())
        return generator.generateKey()
    }

    fun save(data: JSONObject) = encrypt(file,data.toString().toByteArray(),null)

    private fun encrypt(file:AtomicFile, data:ByteArray, binding:String?) {
        val key = store().getKey(alias,null) as? SecretKey ?: generate()
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE,key)
        check(cipher.iv.size == 12)
        if(binding!=null) cipher.updateAAD(binding.toByteArray())
        val bytes = cipher.iv + cipher.doFinal(data)
        val out = file.startWrite()
        try {
            out.write(bytes)
            file.finishWrite(out)
        } catch (e: Exception) {
            file.failWrite(out)
            throw e
        }
    }

    fun read() = JSONObject(String(decrypt(file,null),Charsets.UTF_8))

    private fun decrypt(file:AtomicFile,binding:String?):ByteArray {
        val bytes = file.readFully()
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, store().getKey(alias,null), GCMParameterSpec(128,bytes,0,12))
        if(binding!=null) cipher.updateAAD(binding.toByteArray())
        return cipher.doFinal(bytes,12,bytes.size-12)
    }

    private fun name(account:String,doc:Document):String {
        val key="$account|"+doc.path+"|"+doc.version
        return java.security.MessageDigest.getInstance("SHA-256").digest(key.toByteArray())
            .joinToString("") { "%02x".format(it) }
    }

    fun keep(account:String,doc:Document,bytes:ByteArray) {
        val key=name(account,doc)
        folder.mkdirs()
        encrypt(AtomicFile(File(folder,key)),bytes,key)
    }

    fun cached(account:String,doc:Document):ByteArray? {
        val key=name(account,doc)
        val target=AtomicFile(File(folder,key))
        return if(target.baseFile.exists()) decrypt(target,key) else null
    }

    fun prune(family:Family) {
        val live=family.documents().map { name(family.account,it) }.toSet()
        folder.listFiles()?.filterNot { it.name in live }?.forEach { check(it.delete()) }
    }

    fun clear() {
        folder.deleteRecursively()
        file.delete()
        store().deleteEntry(alias)
    }
}
