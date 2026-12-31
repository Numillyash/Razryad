# Разряд / Razryad

Библиотека целых чисел произвольной точности с двумя независимыми ядрами:
[C++17](cpp/razryad.hpp) и [Rust 2021](rust/src/lib.rs). Оба реализуют один
математический контракт и не требуют внешних библиотек длинной арифметики.

**[Матрица операций и план версии 1.0](docs/inventory.ru.md)** · [Микроконтроллеры](embedded/README.md) · [Сравнение с GMP](bench/native64/comparison.md)

**[Скачать 0.2.0 для Windows и Linux x86-64](https://github.com/Numillyash/Razryad/releases/tag/v0.2.0)** · [Подключение](docs/bindings.ru.md) · [Apache-2.0](LICENSE) · [Авторы](AUTHORS.md)

Экспериментальный выпуск 0.2.0. Представление — отдельный знак и массив
32-битных слов. API может меняться. Это настольная сборка с динамической памятью,
не криптографический модуль. Проект вырос из [курсовой работы 2022 года](https://github.com/Numillyash/Coursework).

В 0.2.0 исправлено время жизни объектов Python. [Состав поставки и проверки](docs/release.ru.md).

В main готовится 0.3.0: [двоичный обмен](docs/bindings.ru.md#двоичный-обмен-main-начиная-с-030), [BE/LE, дополнительный код и HEX](docs/bindings.ru.md#обмен-с-внешними-форматами) и объектные [Java BigInt](bindings/java/BigInt.java) и [C# BigInt](bindings/csharp/BigInt.cs). Они не входят в архивы 0.2.0.

## Быстрый старт

Скачайте архив для своей системы, проверьте SHA-256 по файлу SHA256SUMS.txt
из релиза и распакуйте архив. В каталоге с распакованными файлами выполните
для Python 3.10+ (в Linux замените python на python3):

```sh
python -m pip install --no-index --find-links . razryad==0.2.0
python choose.py
```

Сколько разных наборов из пяти карт можно выбрать из колоды в 52 карты?

```python
from razryad import BigInt

print(BigInt(52).binomial(5))  # 2598960
print(BigInt(100).fibonacci())  # 354224848179261915075
```

Python-пакет содержит ядро C++. Для переключения на Rust укажите абсолютный
путь к его DLL или SO в RAZRYAD_LIBRARY перед запуском Python.

| Интерфейс | Что использовать |
|---|---|
| C++ | [Заголовок из исходников](cpp/razryad.hpp) |
| Rust | [Локальная зависимость Cargo](rust/Cargo.toml) |
| C | [ABI v1](abi/razryad.h), одна DLL или SO и [пример](examples/fib.c) |
| Python | Wheel в архиве, [пример](examples/choose.py) |
| Java | JAR, соответствующий JNI-мост и одно ядро |
| C# | Пакет NuGet в Windows-архиве и одно ядро, .NET 9 |

## Арифметика

Уже работают BigUint и BigInt, десятичный ввод/вывод, сравнение, смена знака,
сложение, вычитание, школьное умножение, евклидово деление, целочисленные
корни с остатком, факториал (0…10 000), возведение в степень, НОД и НОК,
побитовые операции, сдвиги, биномиальные коэффициенты и числа Фибоначчи.

| Команда обоих драйверов | Ответ | Правило |
|---|---|---|
| `rootrem -30 3` | `-3 -3` | Нечётный корень отрицательного числа округляем к нулю. |
| `shr -3 1` | `-2` | Арифметический сдвиг округляет вниз. |
| `binom 52 5` | `2598960` | Число сочетаний без повторений. |
| `fib 10` | `55` | Нумерация с F(0) = 0. |
| `square -12` | `144` | Квадрат целого числа, знак результата неотрицательный. |
| `pow -2 5` | `-32` | Двоичное возведение в степень. 0⁰ = 1. В драйвере показатель 0…10 000, в ядре — u32. |
| `gcd -84 30` | `6` | Двоичный НОД для модулей. НОД(0, 0) = 0. |
| `lcm -84 30` | `420` | Сначала делим модуль на НОД, затем умножаем на второй модуль. Если один аргумент ноль, ответ ноль. |

Пример: в обоих драйверах `divrem -7 -3` даёт `3 2`, поскольку −7 = 3·(−3)+2.
Для `sqrtrem 8` ответ `2 4`, поскольку 8 = 2²+4. Остаток корня не равен
остатку деления на корень. Неверный ввод → invalid, нулевой делитель →
division_by_zero, выход за область функции → domain.

## Как устроена библиотека

- [Архитектура и выбор представления](docs/core-v1.ru.md) · [Сравнение с дополнительным кодом](experiment/README.md)
- [Корни, побитовые операции, комбинаторика и сравнение семи реализаций](docs/extended.ru.md)
- [Умножение, квадрат и метод Ньютона](docs/square.ru.md)
- [НОД и НОК: время и память](docs/gcd.ru.md)
- Первоначальные замеры: [Linux/WSL](docs/external.ru.md) и [Windows](docs/benchmarks.ru.md)
- [Происхождение исходников](docs/sources.ru.md)

## Проверка на Windows (PowerShell из корня)

```powershell
python -B tests/check_vectors.py
New-Item -ItemType Directory -Force build | Out-Null
g++ -std=c++17 -O2 tests/interface.cpp -o build/interface.exe
./build/interface.exe
g++ -std=c++17 -O2 cpp/replay.cpp -o build/cpp.exe
cargo test --offline --release --manifest-path rust/Cargo.toml
cargo build --offline --release --manifest-path rust/Cargo.toml --target-dir build/rust --example replay
python -B tests/native.py build/cpp.exe build/rust/release/examples/replay.exe
```

Первая команда проверяет [примеры](tests/integers.json) средствами Python 3.10+.
Последняя сверяет оба исполняемых файла с Python на 100 000 парах (seed 126),
проверяет соседей точных квадратов, факториалы и ошибки. Входы и эталон
одинаковы для обоих процессов. Для короткого прогона добавьте `--count 1000`.

## Микроконтроллеры

[Многоуровневая Карацуба: пороги и память на RP2040 и ESP32-C3](embedded/sim/karatsuba.ru.md)

[RP2040 и ESP32-C3: симуляция C++ и Rust, сравнение умножения](embedded/sim/README.md)

[Razryad Fixed](embedded/README.md) — отдельный экспериментальный профиль
после v0.1.0: C++11 и Rust no_std, слова по 16 бит, ёмкость задаётся при
компиляции. Сравнение, сложение, вычитание, умножение и евклидово деление
проверены на ПК и в симуляторе ATmega328P. Доступны также побитовые операции,
сдвиги, НОД, НОК, степени, корни и [пример Arduino Uno](embedded/arduino/FixedDemo/FixedDemo.ino).
[Сравнение W8, W16 и W32](embedded/avr/README.md). В настольные архивы не входит.

## Исследования и экспериментальные профили

[W8 / W16 / W32: НОД, НОК, степени, корни, факториалы](embedded/math.md)

[W8 / W16 / W32: арифметика без кучи, AVR / RP2040](embedded/words.md)

[W64: mul_into / divrem_into без выделения памяти](bench/native64/into.md)

[W64: общий буфер Burnikel–Ziegler / Karatsuba](bench/native64/arena.md)

[Burnikel–Ziegler: память и время, C++ / Rust](bench/native64/bz-reuse.md)

[Burnikel–Ziegler: эксперимент 2n/n, C++ / Rust](bench/native64/bz.md)

[W64: деление с остатком, C++ / Rust](bench/native64/div-signed.md)

[Корни степеней 3–32 и новые замеры против GMP](bench/native64/nth.md)

[Блочный квадратный корень с остатком: C++ и Rust, замеры до и после](bench/native64/sqrt.md)

[Ночной аудит: изменения, результаты и ограничения](docs/night-2026-12-31.ru.md)

[Корни в профиле --fast: метод Ньютона и сопоставление с GMP](bench/native64/roots.md)

[Сравнение с GMP по всем 21 операциям и десятичному вводу-выводу](bench/native64/comparison.md)

[Профиль x86-64 в одной команде: W64, Карацуба, Лемер и деление](bench/native64/fast.md)

[Гибридный НОД Лемера в W64: C++ и Rust](bench/native64/lehmer.md)

[Профиль x86-64: ускорение квадрата и деления](bench/native64/square-div.md)

[Как ускорилось умножение: W64, Карацуба, BMI2/ADX и Toom-3](bench/native64/leaf.md)

На x86-64 доступна [сборка W64 для C++ и Rust](docs/bindings.ru.md#из-исходников)
с общим C ABI v1. Команда: `python -B abi/build.py --w64`. По умолчанию — W32.

[W64 с автоматическим выбором умножения: сравнение с GMP](bench/native64/auto.md)

[Нативное хранение W64: 21 операция, ввод-вывод и разбор регрессии НОД](bench/native64/README.md)

[Эксперимент x86-64: Карацуба W32/W64 и стоимость упаковки](bench/desktop/README.md)
