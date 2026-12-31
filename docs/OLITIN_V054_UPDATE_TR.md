# Olitin v0.5.4 Güncelleme Dokümantasyonu

Olitin **v0.5.4**, tembel rastgele seçim operatörü (`-?-`), HTML/RichText tarzı terminal biçimlendirme (`richPrint`, `richInput`, `richFormat`), durumsal yorumlar (`|?`, `|!`, `|?><`, `|!><`), hata-güvenli `@SituationalCommentErrorState` (`@SCES`), tüm `@Tag` kısaltmaları, normal `import` sistemi, özel tür kilidi ve Olitin'in ilk yerleşik animasyon kütüphanesi olan **`glide`**'ı getirir.

> **Not:** GitHub Markdown önizleyicisi henüz `olitin` dilini yerleşik olarak tanımadığı için kod blokları en yakın renklendirmeyi sağlayan `lua` etiketiyle biçimlendirilmiştir. VS Code'da `olitin-vscode-0.5.4.vsix` eklentisi kurulu olduğunda `.oli` ve `.olitin` dosyalarında tam Olitin renklendirmesi ve canlı uyarılar çalışır.

---

## 1. `-?-` Tembel Rastgele Seçim Operatörü

Verilen seçeneklerden yalnızca **1 tanesini** rastgele seçer ve **sadece seçilen dalı çalıştırır** (lazy evaluation). Parantezsiz zincirlerde her dal eşit $1/N$ şansa sahiptir; parantezle ağırlıklı olasılık kurulabilir.

```lua
| Komut olarak (yalnizca 1 tanesi ekrana yazilir — her biri 1/3 sans):
print("Secenek 1") -?- print("Secenek 2") -?- print("Secenek 3")

| Deger dondurerek:
variable odul = "Altin" -?- "Elmas" -?- "Zumrut"

| Parantez ile agirlikli olasilik (%50 A, %25 B, %25 C):
variable agirlikli = "A" -?- ("B" -?- "C")
```

---

## 2. `richPrint`, `richInput` ve `richFormat` (HTML / RichText Tarzı Çıktı)

Roblox Studio'daki `RichText` mantığını terminale taşır. `richPrint` ekrana basar, `richInput` biçimli istemle kullanıcıdan veri alır, `richFormat` ise ANSI kodlu `string` döndürür.

**Desteklenen Etiketler:** `<b>` / `<strong>`, `<i>` / `<em>`, `<u>` (isteğe bağlı `color="..."`), `<s>` / `<strike>`, `<dim>`, `<font color="..." bg="...">`, `<color="...">`, `<bg color="...">`, `<mark>`, `<br>` ve `&lt;`, `&gt;`, `&amp;` kaçışları. Renk olarak `#HEX`, `rgb(r,g,b)` veya `red`, `cyan`, `gold` gibi isimler kabul edilir.

```lua
richPrint("<b><font color=\"#00FFAA\">Olitin</font></b> <i>v0.5.4</i> <u color=\"yellow\">hazir!</u>")
variable ad = richInput("<b><font color=\"cyan\">Adin:</font></b> ")
variable stil = richFormat("<mark>UYARI</mark> <s>Eski</s><br>Yeni satir")
print(stil)
```

---

## 3. Durumsal Yorumlar (`|?`, `|!`, `|?><`, `|!><`) ve `@SCES`

Koşula göre koda dahil edilen veya yorum gibi atlanan satır ve satır içi yorumlardır.

| Biçim | Çalışma Koşulu | Örnek |
| :--- | :--- | :--- |
| `\|?(koşul) komut` | Koşul `true` ise çalışır | `\|?(debug) print("Log acik")` |
| `\|!(koşul) komut` | Koşul `false` ise çalışır | `\|!(debug) print("Release")` |
| `\|?(koşul)> parça <` | Satır içi — `true` ise eklenir | `print("Selam", \|?(vip)> "[VIP]" <)` |
| `\|!(koşul)> parça <` | Satır içi — `false` ise eklenir | `variable s = "Hos geldin" \|!(vip)> .. " [Uye]" <` |
| `\|? komut` *(`@SCES` ile)* | Koşulsuz — hata vermezse çalışır | `@SCES` altında `\|? prit(x)` |

### `@SituationalCommentErrorState` (`@SCES`)

* Koşul sağlanıp satır çalıştırıldığında **çalışma zamanı (runtime)** veya **sözdizimi (syntax)** hatası oluşursa program çökmez, o satır sessizce atlanır.
* `@SCES("log")` kullanıldığında atlanan hatanın sebebi terminale soluk gri bir bilgi mesajı olarak yazılır.
* Altında hiç durumsal yorum (`|?` / `|!`) olmayan gereksiz bir `@SCES` yazılırsa Olitin etiketi yok sayıp terminale sarı uyarı basar; VS Code eklentisi de etiket altını **sarı dalgalı çizgiyle** işaretler.

```lua
variable x = true

@SituationalCommentErrorState
|?(x == true) prit(x)          | Hata verdigi icin sessizce atlanir

@SCES("log")
|?(x == true) print(((         | Bozuk sozdizimi de yakalanir ve loglanir

@SCES
print("Guvenli", |?(x)> tanimsiz + 1 <)   | Sadece "Guvenli" yazilir
```

---

## 4. Tüm `@Tag` Kısaltmaları

Tüm etiketler hem uzun adlarıyla hem kısa biçimleriyle birebir aynı şekilde çalışır:

| Tam Etiket | Kısaltma | Açıklama |
| :--- | :---: | :--- |
| `@NoNullable` | `@NN` | `null` değerini yasaklar |
| `@NoAssignCancel` | `@NAC` | İç `print` nedeniyle atama iptalini engeller |
| `@NoPrintCancel` | `@NPC` | İç `return` nedeniyle `print` iptalini engeller |
| `@NoSelfReturnEffect` | `@NSRE` | Üst bloktaki `selfReturn` aktarımını yok sayar |
| `@SituationalCommentErrorState` | `@SCES` | Hata veren durumsal yorumları güvenle atlar (`@SCES("log")`) |
| `@Override` | `@Ovr` | Üst sınıf metodunu ezdiğini doğrular |
| `@Final` | `@Fin` | Kalıtımı veya metot ezmeyi kilitler |
| `@Abstract` | `@Abs` | Soyut sınıf veya metot tanımlar |
| `@Static` | `@Stat` | Sınıf/struct'a ait statik alan veya metot |
| `@Protected` | `@Prot` | Yalnızca sınıf ve alt sınıflardan erişilir |
| `@Cache` | `@Cch` | Fonksiyon sonuçlarını önbelleğe alır |
| `@Deprecated` | `@Dep` | Uyarı basar + VS Code'da üstü çizili gösterir |

---

## 5. `import` Sistemi ve Özel Tür Kilidi

* **`import`:** Önce Olitin'in yerleşik kütüphanelerine (`glide` gibi), yoksa proje klasöründeki `.oli` / `.olitin` dosyalarına bakar. `import mod as m` ve `from mod import sembol` biçimlerini (`local` desteğiyle) destekler.
* **Özel Tür Kilidi:** Artık yalnızca `int`, `float`, `string` değil; `class`, `struct`, `enum` ve `Glide` gibi yerleşik türler de değişkenlerde ve fonksiyon parametrelerinde tip zorlamalı kullanılabilir:

```lua
import glide
from glide import Glide

Glide variable anim = glide.create({ x = 0.0 }, 1.0, { x = 100.0 })

struct Vec2
    float variable x = 0.0
    float variable y = 0.0
end

Vec2 variable konum = Vec2(3.0, 4.0)
```

---

## 6. `glide` Yerleşik Animasyon Kütüphanesi

Olitin'in ilk yerleşik kütüphanesidir. Değerleri ve nesne alanlarını arka planda programı dondurmadan yumuşak şekilde hedef değerlere taşır.

* **Desteklenen Türler:** `float`, `int` (her karede yuvarlanarak), `Color3` / `color`, `string` (tüm karakter kodları eşzamanlı kaydırılır — eksik harfler güvenli yazdırılabilir boşluk `32` tabanından başlar; ayrıca `stringMode = "typewriter"` seçeneği de vardır). `bool` alanları dokunulmadan atlanır.
* **Easing Stilleri (`glide.Style`):** `Linear`, `Quad`, `Cubic`, `Quart`, `Quint`, `Sine`, `Expo`, `Circ`, `Back`, `Elastic`, `Bounce`.
* **Easing Yönleri (`glide.Direction`):** `In`, `Out`, `InOut` ve **`OutIn`**.
* **Kontroller (`Glide` nesnesi):** `.play()`, `.pause()`, `.resume()`, `.cancel()`, `.wait()`, `.state`, `.progress`, `.isPlaying`, `.isPaused`, `.isCancelled`, `.isDone`.
* **İsteğe Bağlı Olay Fonksiyonları:** `onPlay`, `onPause`, `onResume`, `onCancel`, `onUpdate`, `onComplete` + `delay`, `repeat` (`-1` sonsuz), `yoyo`, `fps`.

```lua
import glide
from glide import Glide

variable oyuncu = { x = 0.0, hp = 100, yazi = "abc", renk = color.red }

Glide variable anim = glide.create(oyuncu, {
    duration = 1.2,
    style = glide.Style.Quad,
    direction = glide.Direction.OutIn,
    fps = 60,
    onPlay = () => print("Basladi!"),
    onCancel = () => print("Iptal edildi!"),
    onComplete = () => print("Bitti!")
}, {
    x = 100.0,
    hp = 25,
    yazi = "tygh",
    renk = color.cyan
})

anim.play()
anim.wait()

| Tekil deger (veya struct) icin kisa yol:
variable a = glide.value(0.0, 1.0, 0.8, glide.Style.Sine, (v) => do
    print(`Ilerleme: {math.round(v * 100)}%`)
end)
a.wait()
```

---

## 7. VS Code Eklentisi v0.5.4 Yenilikleri

* `@Deprecated` ve `@Dep` kısaltmalarının ikisi de canlı üstü çizili gösterimi destekler.
* Gereksiz `@SituationalCommentErrorState` / `@SCES` etiketleri ve sınıf/struct dışına yazılan `@Override`/`@Static`/`@Protected` etiketleri için canlı **sarı dalgalı uyarılar** eklendi.
* `-?-`, `|?`, `|!`, `import`, `richPrint`/`richInput`/`richFormat`, `glide`, özel tür kilidi renklendirmesi, tüm kısa `@Tag` tamamlamaları ve yeni snippet'ler (`glide`, `rprint`, `sces`) eklendi.
