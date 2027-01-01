# Olitin v0.5.7 Güncelleme Notları (Türkçe)

**Olitin v0.5.7**, **Olitin Studio v0.5.7**, **VS Code Eklentisi v0.5.7** ve **Acode Eklentisi v0.5.7**; dil çekirdeğine yeni standart kütüphaneler, bitwise operatörler, zengin uyarı/hata/IO kanalları, gerçek çalışma zamanı çağrı yığını (Stack Trace), `space3d` arka yüz eleme (Backface Culling) ve Android/mobil çoklu dokunmatik desteği getiren büyük özellik güncellemesidir.

## 1. Bitwise Operatörler, `bit32` ve Hex/Binary Sabitler
- **İki Biçim Birden:** Hem sembolik (`&`, `\|`, `^`, `~`, `<<`, `>>`, bileşik `&=`, `\|=`, `^=`, `<<=`, `>>=`) hem de `and`/`or`/`not` ile uyumlu kelime biçimleri (`band`, `bor`, `bxor`, `bnot`, `lshift`, `rshift`).
- **Hex & Binary Tam Sayı Sabitleri:** `0xFF`, `0xA0_0D` ve `0b1010_0101` doğrudan desteklenir.
- **`bit32` Kütüphanesi (14 Fonksiyon):** `band`, `bor`, `bxor`, `bnot`, `btest`, `lshift`, `rshift`, `arshift`, `lrotate`, `rrotate`, `extract`, `replace`, `countlz`, `countrz`.

## 2. Zengin Uyarı/Hata/IO, `assert` ve Çalışma Zamanı Çağrı Yığını (Stack Trace)
- **`warn(...)` & `richWarn(...)`:** Programı durdurmadan `stderr` akışına sarı veya RichText renkli gerçek `[WARN]` uyarısı yazar.
- **`richError(...)` & `assert(kosul, mesaj?)`:** Özel renkli hata seviyeleri oluşturabilirsiniz (örn. yeşil `[SV1]`, mavi `[SV2]`, mor `[SV3]`); `try ... catch e ... end` bloğu içinde yakalanabilir, yakalanmazsa programı tam **Stack Trace** ile durdurur.
- **Zengin IO Varyantları:** `io.richWrite(...)`, `io.richRead(...)`, açık dosya tutamaçlarında `file.richWrite(...)` ve `fs.richWriteText(yol, metin)`.
- **Stack Trace:** Çalışma zamanı hatalarında artık yalnızca son satır değil, tüm çağrı zinciri (`at level1 -> at level2 -> at level3`) satır/sütun bilgisiyle raporlanır.

## 3. Yeni Standart Kütüphaneler
- **`tagger` (`ObjectTag` — CollectionService karşılığı):** `add`, `remove`, `has`, `get`, `getTags`, `clear`, `allTags`, `onAdded`, `onRemoved` + `Object3D` ve `UIElement` üstünde `.addTag()`, `.removeTag()`, `.hasTag()`, `.getTags()`, `.destroy()`.
- **`decay` (Debris karşılığı):** `decay.after(obj, saniye [, onExpire])`, `cancel`, `remaining`, `count`, `clear`. Süre dolunca `Object3D`, `UIElement`, `ParticleEmitter`, `Sound` nesnelerini sahneden güvenle kaldırır ve `tagger` etiketlerini otomatik temizler.
- **`coroutine` + `flow` + `task.defer`:** Derin yığınlı Lua tarzı `coroutine` (`create`, `resume`, `yield`, `status`, `wrap`, `running`, `isyieldable`, `close`) ve `for v in akis do` döngüsüyle doğrudan gezilebilen modern **`flow`** üreteçleri (`create`, `yield`, `from`, `range`, `.next()`, `.reset()`, `.take()`, `.collect()`, `.close()`).
- **`chrono`:** `now`, `clock`, `ms`, `since`, `date`, `format`, `parts`, `sleep`, `measure(fn)`.
- **`json` & `fs`:** `json.encode`/`decode`/`tryDecode` ve `fs.exists`, `isFile`, `isDir`, `readText`, `writeText`, `richWriteText`, `appendText`, `mkdir`, `remove`, `rename`, `copy`, `listDir`, `cwd`, `join`, `basename`, `dirname`, `ext`, `abspath`, `size`.
- **`signal`:** Roblox `BindableEvent` tarzı özel olay sistemi (`signal.new`, `connect`, `once`, `fire`, `wait`, `disconnectAll`).

## 4. `space3d` v0.5.7 — Backface Culling & Mobil Çoklu Dokunmatik (`scene.touch`)
- **Backface Culling:** `scene.backfaceCulling` (varsayılan `true`) ve obje bazlı `obj.doubleSided` (`Mesh.plane` ve `Glass` için otomatik `true`), hem OpenGL (`GL_CULL_FACE`) hem yazılım çizicisinde aktif; `Pyramid` ve `Cylinder` üçgen sarımları dışa dönük olacak şekilde düzeltildi; `scene.objects` okunabilir hâle getirildi.
- **Mobil Çoklu Dokunmatik (`scene.touch`):** `onTap`, `onDoubleTap`, `onLongPress`, `onDrag`, `onPinch`, `onTwoFingerDrag`, çoklu parmak listesi (`fingers`, `count`, `isTouching`), UI butonuna basılı tutarken ikinci parmakla kamera döndürme ve PC'de test için `simulateWithMouse = true`.

## 5. Olitin Studio, VS Code & Acode v0.5.7
- **Olitin Studio v0.5.7:** Alt konsola **tam ANSI TrueColor/16-renk RichText & Stack Trace renklendirmesi** eklendi (`warn`, `richWarn`, `richError`, `richPrint` canlı renkli görünür); `return`/`selfReturn`'ün fonksiyon dışında yanlış kırmızı hata vermesi düzeltildi; v0.5.7 sözdizimi, otomatik tamamlama ve anlamsal denetleyici güncellendi.
- **VS Code (`olitin-vscode-0.5.7.vsix`) & Acode (`olitin-acode-0.5.7.zip`):** Tüm v0.5.7 operatörleri, sabitleri, kütüphaneleri, snippet'leri ve `scene.touch` tamamlamalarıyla güncellendi.
