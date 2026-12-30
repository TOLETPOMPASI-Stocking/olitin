# Olitin `pyimport` Rehberi / Guide (v0.5.0)

`pyimport`, Olitin kodunun içinden doğrudan Python standart kütüphanelerini ve `olitin pip install` ile kurduğun 3. parti kütüphaneleri (`tkinter`, `pygame`, `requests`, `PIL` vb.) **Olitin sözdizimiyle** kullanmanı sağlar.

*`pyimport` lets you use Python's standard library and third-party packages installed via `olitin pip install` directly inside Olitin using native Olitin syntax.*

---

## 1. Paket Kurma / Installing Packages

Hedef bilgisayarda Python kurulu olmasına gerek yoktur; Olitin kendi gömülü Python ortamını kullanır:

```bash
olitin pip install pygame
olitin pip install requests
olitin pip install pillow
```

---

## 2. `pyimport` Yazım Şekilleri / Import Variants

```olitin
| 1. Standart modül içe aktarma
pyimport json
pyimport random
pyimport os

| 2. Takma ad (alias) ile içe aktarma
pyimport tkinter as tk
pyimport datetime as dt

| 3. Alt modül veya belirli bir sınıf/fonksiyon çekme
from datetime pyimport datetime, date as pydate
from math pyimport factorial

| 4. Yerel kapsamlı (local) içe aktarma — dışarı sızmaz
local pyimport json
```

---

## 3. Otomatik Tip Dönüşümü / Automatic Type Bridging

Olitin ile Python arasında veri alışverişi otomatik yapılır:

| Olitin | ↔ | Python |
| :--- | :---: | :--- |
| `int` / `float` / `string` / `bool` | ↔ | `int` / `float` / `str` / `bool` |
| `null` | ↔ | `None` |
| `table` (1-tabanlı dizi) | → | `list` |
| `table` (anahtar-değer) | → | `dict` |
| `list` / `tuple` | ← | `table` (otomatik 1-tabanlı) |
| `dict` | ← | `table` |
| Olitin `function` / `fn` | → | Python callable (callback!) |

---

## 4. İsimli Argümanlar ve Callback'ler / Keyword Arguments & Callbacks

Python kütüphanelerinde sık kullanılan isimli parametreler (`key = value`) ve geri çağırım (callback) fonksiyonları doğrudan çalışır:

```olitin
pyimport json
pyimport builtins as py

| İsimli argüman (indent = 2)
variable veri = {ad = "Olitin", surum = "0.5.0", ozellikler = {"hizli", "esnek"}}
variable metin = json.dumps(veri, indent = 2)
print(metin)

| Olitin fonksiyonunu Python'a callback olarak gönderme
variable kelimeler = {"zeytin", "dil", "olitin", "ai"}
variable sirali = py.sorted(kelimeler, key = fn(w) return len(w) end)
print(sirali)  | { "ai", "dil", "zeytin", "olitin" }
```

---

## 5. Örnek: Olitin ile Masaüstü Penceresi (`tkinter`)

Hiç ek kurulum gerektirmeden gömülü `tkinter` ile pencere açabilirsin:

```olitin
pyimport tkinter as tk

variable pencere = tk.Tk()
pencere.title("Olitin Masaustu Uygulamasi")
pencere.geometry("360x200")

variable sayac = 0
variable etiket = tk.Label(pencere, text = "Tiklama: 0", font = {"Arial", 16})
etiket.pack(pady = 20)

void function tiklandi()
    sayac += 1
    etiket.config(text = `Tiklama: {sayac}`)
end

variable buton = tk.Button(pencere, text = "Bana Tikla!", command = tiklandi)
buton.pack(pady = 10)

pencere.mainloop()
```

---

## 6. Örnek: Tarih, Dosya Sistemi ve Rastgelelik (`datetime`, `os`, `random`)

```olitin
from datetime pyimport datetime
pyimport os

variable simdi = datetime.now()
print(`Tarih: {simdi.strftime("%Y-%m-%d %H:%M:%S")}`)
print("Mevcut klasor:", os.getcwd())
```

---

## 7. Sık Karşılaşılan İpuçları / Common Tips

* **1-Tabanlı vs 0-Tabanlı:** Python'dan dönen bir `list` Olitin'de otomatik olarak **1-tabanlı `table`** olur (`liste[1]` ilk elemandır). Ancak doğrudan bir Python nesnesinin kendi indeksine erişiyorsan (`py_obj[0]`) Python'ın 0-tabanlı kuralı geçerlidir.
* **Nesne Metotları ve Özellikleri:** Python nesnelerinin hem özelliklerine (`pencere.title`) hem metotlarına (`pencere.mainloop()`) Olitin'deki `.` operatörüyle erişebilirsin.
* **Hata Yakalama:** Python tarafında oluşan hatalar (`ZeroDivisionError`, `FileNotFoundError` vb.) Olitin'in `try ... catch err ... end` bloğuyla normal bir Olitin hatası gibi yakalanabilir.