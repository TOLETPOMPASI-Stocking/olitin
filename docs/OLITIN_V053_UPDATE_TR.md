# Olitin v0.5.3 Güncelleme Dokümantasyonu

Olitin **v0.5.3**, nesne yönelimli programlama (OOP) güvenlik etiketleri, sınıf içi gizlilik kuralları, değer tipleri (`struct`), sabit durumlar (`enum`), otomatik çıkış temizliği (`defer`), ok fonksiyonları (`=>`), null-güvenli operatörler (`??`, `??=`, `?.`, `?[`) ve VS Code'da canlı `@Deprecated` üstü çizili gösterim desteğini getirir.

> **Not:** GitHub Markdown önizleyicisi henüz `olitin` dilini yerleşik olarak tanımadığı için bu dokümandaki kod blokları en yakın renklendirmeyi sağlayan `lua` etiketiyle biçimlendirilmiştir. VS Code'da Olitin eklentisi kurulu olduğunda `.oli` / `.olitin` dosyalarında tüm anahtar kelimeler, kısaltmalar ve `@Tag` etiketleri tam olarak renklendirilir.

---

## 1. OOP & Fonksiyon Etiketleri (`@Tag`)

| Etiket | Kullanıldığı Yer | Ne İşe Yarar? |
| :--- | :--- | :--- |
| `@Override` | Sınıf metodu | Metodun üst sınıftaki bir metodu gerçekten ezdiğini doğrular; isim yanlış yazıldıysa hata verir. |
| `@Final` | Sınıf veya metot | Sınıfta kullanılırsa `extends` edilmesini, metotta kullanılırsa alt sınıfta ezilmesini engeller. |
| `@Abstract` | Sınıf veya metot | Soyut şablon oluşturur. Soyut sınıf doğrudan üretilemez; alt sınıf tüm `@Abstract` metotları yazmak zorundadır. |
| `@Static` | Sınıf/struct alanı veya metodu | Nesneye değil doğrudan sınıfın/struct'ın kendisine aittir (`SinifAdi.metot()`). |
| `@Protected` | Sınıf alanı veya metodu | Sadece tanımlandığı sınıf ve ondan türeyen alt sınıflar içinden erişilebilir; dışarıya kapalıdır. |
| `local` (sınıf içi) | Sınıf/struct alanı veya metodu | **Gerçek private gizlilik:** Yalnızca tanımlandığı sınıfın kendi içinden (`this.gizli`) erişilebilir. |
| `@Cache` | Fonksiyon veya metot | Aynı argümanlarla yapılan çağrıların sonucunu önbelleğe alır (memoization). |
| `@Deprecated` | Fonksiyon, metot, class, struct, enum | Çalışma zamanında sarı uyarı basar; VS Code editöründe ismin üstünü düz çizgiyle çizer. |

### Örnek: `@Abstract`, `@Override`, `@Final`, `@Static`, `@Protected` ve `local`

```lua
@Abstract
class Varlik
    @Static int variable toplam = 0
    local string variable gizliKod = "XYZ-01"   | Yalnizca Varlik icinden erisilir (private)
    @Protected int variable tabanCan = 100      | Varlik ve alt siniflardan erisilir
    string variable ad

    function init(string ad)
        this.ad = ad
        Varlik.toplam += 1
    end

    @Abstract string function sesCikar()
    end

    @Final string function kimlik()
        return `[Varlik: {this.ad}]`
    end

    @Static int function sayi()
        return Varlik.toplam
    end
end

@Final
class Kurt extends Varlik
    function init(string ad)
        super(ad)
        this.tabanCan += 25   | @Protected oldugu icin alt sinif erisebilir
    end

    @Override string function sesCikar()
        return `{this.ad} uluyor! (Can: {this.tabanCan})`
    end
end

variable k = Kurt("Boz")
print(k.kimlik(), "->", k.sesCikar(), "| Toplam:", Varlik.sayi())
```

### Örnek: `@Cache` ve `@Deprecated`

```lua
@Cache
int function fib(int n)
    if n <= 1 then return n end
    return fib(n - 1) + fib(n - 2)
end
print(fib(35))   | 9227465 (milisaniyenin altinda hesaplanir)

@Deprecated("bunun yerine yeniSelam() kullanin")
string function eskiSelam(string ad)
    return "Merhaba " .. ad
end
print(eskiSelam("Olitin"))
```

---

## 2. `struct` (Değer Tipi)

`class` referans tipidir (`b = a` yapıldığında iki değişken aynı nesneyi gösterir). **`struct`** ise **değer tipidir**: atandığında, fonksiyona parametre geçildiğinde veya döndürüldüğünde otomatik kopyalanır ve içeriklerine göre (`a == c`) karşılaştırılır.

* `init` tanımlanmazsa alan sırasına göre veya isimle (`Vec2(3.0, 4.0)` / `Vec2(x = 3.0, y = 4.0)`) otomatik kurucu sağlanır.

```lua
struct Vec2
    float variable x = 0.0
    float variable y = 0.0

    float function uzunluk()
        return math.sqrt(this.x * this.x + this.y * this.y)
    end
end

variable a = Vec2(3.0, 4.0)
variable b = a          | Bagimsiz kopya olusturulur
b.x = 99.0

print(a.x, b.x)         | 3.0  99.0 (a bozulmaz!)
print(a == Vec2(3, 4))  | true (deger esitligi)
```

---

## 3. `enum` (Sabit Durumlar)

İki farklı yazım biçimini de destekler: süslü parantezli (`enum Ad { ... }`) veya bloklu (`enum Ad ... end`). Değer verilmezse 1'den başlayarak otomatik artar.

```lua
enum Yon { Kuzey, Guney, Dogu, Bati }

enum HttpDurum
    Tamam = 200
    Bulunamadi = 404
    Hata = 500
end

variable durum = HttpDurum.Bulunamadi
print(durum, durum.name, durum.value)         | HttpDurum.Bulunamadi  Bulunamadi  404
print(HttpDurum.fromValue(200) == HttpDurum.Tamam)  | true
print(Yon.Kuzey in Yon, len(Yon))             | true  4

for y in Yon do
    print(y.name, "->", y.value)
end
```

---

## 4. Ok Fonksiyonları (Lambda `=>`)

Kısa tek satırlık fonksiyonlar için `function ... end` yerine daha sade bir alternatiftir. Çok satırlı blok için `=> do ... end` yazılabilir.

```lua
variable ikiKat = x => x * 2
variable topla = (int a, int b = 10) => a + b
variable kareArtir = (x) => do
    local variable y = x + 1
    return y * y
end

table variable sayilar = {5, 1, 9, 3, 7}
table.sort(sayilar, (a, b) => a > b)
print(sayilar)   | { 9, 7, 5, 3, 1 }
```

---

## 5. Null Operatörleri (`??`, `??=`, `?.`, `?[`, `?.()`)

| Operatör | Anlamı | Örnek |
| :--- | :--- | :--- |
| `a ?? b` | `a` yalnızca `null` (veya `void`) ise `b` döner (`false` ve `0` korunur). | `variable tema = gelen ?? "Koyu"` |
| `a ??= b` | `a` yalnızca `null` ise `b` değerini atar. | `ayar.tema ??= "Varsayilan"` |
| `a?.alan` | `a` `null` ise hata vermeden `null` döner. | `oyuncu?.silah?.hasar ?? 0` |
| `a?[i]` | `a` `null` ise güvenli şekilde `null` döner. | `liste?[1] ?? -1` |
| `fn?.(x)` | `fn` `null` ise çağırmaz, `null` döner. | `callback?.("bitti")` |

```lua
variable veri = null
variable ad = veri?.profil?.ad ?? "Misafir"
variable ilk = veri?[1] ?? -1

variable x = null
x ??= 42
x ??= 100   | x artik null olmadigi icin degismez (42 kalir)
```

---

## 6. `defer` (Çıkışta Otomatik Çalıştır)

Bulunduğu fonksiyon veya blok sona erdiğinde — normal bitişte, erken `return` durumunda veya `throw` ile hata fırlatılsa bile — kayıtlı temizlik kodunu **LIFO (son yazılan ilk çalışır)** sırasıyla otomatik yürütür.

```lua
function dosyaIslem()
    print("1. Acildi")
    defer print("3. En son temizlik")
    defer do
        print("2. Ara temizlik")
    end
    return "OK"
end

print(dosyaIslem())
```

---

## 7. VS Code Eklentisi v0.5.3 Yenilikleri

* **`@Deprecated` üstü çizili gösterimi:** `@Deprecated` ile işaretlenen tüm fonksiyon, metot, sınıf, struct ve enum isimleri hem tanımında hem dosya içindeki tüm kullanımlarında otomatik olarak üstü çizili görünür ve üzerine gelindiğinde açıklama mesajını gösterir.
* Yeni anahtar kelimeler (`struct`, `enum`, `defer`), operatörler (`=>`, `??`, `??=`, `?.`, `?[`), yeni `@Tag` tamamlamaları ve kod şablonları (snippets) eklendi.
