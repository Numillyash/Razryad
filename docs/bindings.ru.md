# Razryad 0.1.0: подключение и сборка

Настольный прототип ABI v1. Для приложения достаточно **одного** поставщика:
razryad_cpp или razryad_rust. В Windows это DLL, в Linux — lib*.so.
Имена экспортируемых функций одинаковы. Не передавайте объекты между поставщиками.
Архивы для x86-64 собираются локально, без публикации пакетов.

## Python 3.10+

Установите wheel из распакованного архива подходящей платформы:
`python -m pip install --no-index путь-к-файлу.whl`. В нём уже есть C++.
Чтобы выбрать Rust, задайте RAZRYAD_LIBRARY абсолютным путём к его DLL или SO
**до импорта** и запустите новый процесс.

```python
from razryad import BigInt

x = BigInt("18446744073709551616")
assert (x + 1) ** 2 == x.square() + 2*x + 1
assert BigInt(52).binomial(5) == 2598960
assert BigInt(-30).rootrem(3) == (-3, -3)
assert divmod(BigInt(-7), -3) == (2, -1)
assert BigInt(-7).divrem(-3) == (3, 2)
```

Деление //, % и divmod следуют Python, а divrem всегда возвращает
неотрицательный остаток. Операции сохраняют числа в нативных объектах.
Десятичные преобразования Python int могут ограничиваться настройками
интерпретатора; для очень длинных чисел используйте строки. Не поддерживаются
дробная арифметика, отрицательные показатели и трёхаргументный pow.

## C и C++

Заголовок razryad.h описывает 21 операцию и коды ошибок. Линкуйте только
одного поставщика. Проверяйте все статусы: 0 — успех, 1 — неверный ввод,
2 — область определения, 3 — нулевой делитель, 4 — малый буфер, 5 — внутренняя
ошибка. Все параметры длины задаются в байтах без завершающего нуля.

```c
#include "razryad.h"
#include <stdio.h>
int main(void) {
    rz_int *x = NULL, *y = NULL;
    char text[64];
    size_t n = 0;
    int rc = razryad_v1_parse("100", 3, &x);
    if (!rc) rc = razryad_v1_apply(RZ_FIB, x, NULL, &y, NULL);
    if (!rc) rc = razryad_v1_format(y, text, sizeof text, &n);
    if (!rc) fwrite(text, 1, n, stdout);
    razryad_v1_release(y);
    razryad_v1_release(x);
    return rc;
}
```

Для запроса длины передайте NULL и 0 вместо буфера и ёмкости. При нехватке
буфера частичной записи нет. Каждый полученный объект освобождается ровно
один раз. Не передавайте недействительные указатели. Rust FFI изолирован
от безопасного ядра; ошибки исчерпания памяти могут завершить процесс.
Передавайте только доверенные пути библиотек. Показатель, степень корня,
индексы и длины сдвигов на границе ABI ограничены 10 000.

## C# и Java

Первые адаптеры принимают десятичные строки и возвращают массив из одной
или двух строк. Они не сохраняют нативное состояние между вызовами.
Укажите RAZRYAD_LIBRARY абсолютным путём к выбранной нативной библиотеке.
Пакет NuGet для .NET 9 содержит управляемый адаптер, не саму DLL ядра.
Добавьте nupkg через локальный источник NuGet. Пример:

```csharp
using Razryad;
var qr = Integers.Apply(Op.DivRem, "-7", "-3"); // ["3", "2"]
```

Java: включите razryad.jar в classpath, передайте JVM
`-Drazryad.bridge=абсолютный-путь` к jni_cpp или jni_rust, соответствующему
выбранному ядру. Храните мост и ядро в одном каталоге. В Windows JAR собран
JDK 8, в Linux — JDK 11.

```java
import org.razryad.Razryad;
// Внутри метода:
String[] f = Razryad.apply(Razryad.Op.FIB, "100", null);
```

## Из исходников

Из корня с Python, gcc/g++ (MinGW на Windows) и Cargo/Rust в PATH.
Для Java нужен JDK (JAVA_HOME), для C# — SDK .NET 9 и его targeting pack.
Используйте python3 вместо python на Linux.

```sh
python abi/build.py --java --dotnet
python bindings/python/wheel_build.py
python abi/archive.py
```

Флаги Java и .NET необязательны. В Linux проверена сборка с --java без
--dotnet. Результаты в build/windows или build/linux. Сборка запускает
тесты C и Python для обоих поставщиков, а при наличии флагов — также
примеры Java и C#. Linux wheel не сертифицирован как manylinux.
