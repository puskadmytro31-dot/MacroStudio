from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QTextBrowser

from core.i18n import tr
from . import scaling


def _table_style(scale=1.0) -> str:
    """Stylesheet for the help document.

    Uses the app's own palette (see resources/style.qss) rather than a
    parallel set of greys — the page previously mixed #1a1a1a / #131313 /
    #2a2a2a into a window painted in #17181a / #1c1d20 / #2c2d31, which
    read as a foreign document embedded in the app.

    QTextBrowser renders its own isolated document, so it doesn't inherit
    the scaled application stylesheet; the sizes here are scaled explicitly
    by the caller instead."""
    def s(px):
        return max(1, round(px * scale))

    return f"""
<style>
body {{ line-height: 1.55; color: #c7c8cc; }}
h2 {{
    font-size: {s(15)}px; color: #ffffff;
    margin-top: {s(28)}px; margin-bottom: {s(10)}px;
    padding: {s(8)}px 0 {s(8)}px {s(12)}px;
    border-left: {s(3)}px solid #f2f2f3;
}}
h3 {{
    font-size: {s(13)}px; color: #dcdde0;
    margin-top: {s(18)}px; margin-bottom: {s(6)}px;
}}
p {{ color: #c7c8cc; font-size: {s(13)}px; }}
table {{ border-collapse: collapse; margin: {s(10)}px 0 {s(18)}px 0; }}
td, th {{
    border: 1px solid #2c2d31; padding: {s(7)}px {s(11)}px; text-align: left;
    color: #c7c8cc; font-size: {s(13)}px;
}}
th {{ color: #ffffff; background-color: #2c2d31; font-weight: 600; }}
tr:nth-child(even) td {{ background-color: #1c1d20; }}
code {{
    background-color: #232428; color: #ffffff; padding: {s(2)}px {s(6)}px;
    border-radius: {s(4)}px; font-family: "Cascadia Mono", Consolas, monospace;
}}
pre {{
    background-color: #131416; border: 1px solid #2c2d31; border-radius: {s(9)}px;
    padding: {s(10)}px {s(14)}px; color: #e3e4e7;
    font-family: "Cascadia Mono", Consolas, monospace; font-size: {s(12)}px;
}}
.tip {{
    background-color: #1a1b1e; border-left: {s(3)}px solid #4a4b52;
    border-radius: {s(7)}px; padding: {s(9)}px {s(12)}px; margin: {s(12)}px 0;
    color: #a9abb1; font-size: {s(12)}px;
}}
hr {{ border: none; border-top: 1px solid #2c2d31; margin: {s(26)}px 0; }}
</style>
"""


HELP_BODY_RU = """
<h2>Основные команды</h2>
<table>
<tr><th>Команда</th><th>Что делает</th></tr>
<tr><td><code>hold W 20s</code></td><td>Удерживать клавишу W 20 секунд</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Нажать пробел 20 раз подряд</td></tr>
<tr><td><code>wait 1.5s</code></td><td>Подождать 1.5 секунды</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Мгновенно переместить курсор в точку</td></tr>
</table>
<p>Буква <code>s</code> после числа необязательна — <code>hold W 20</code> и <code>hold W 20s</code>
работают одинаково, но со временем читать код с <code>s</code> удобнее.</p>

<h2>Клавиши и координаты</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Переместиться в точку и кликнуть 20 раз</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Переместиться и удерживать ПКМ 0.5с</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Работает для любой клавиши, не только мыши</td></tr>
</table>
<p>Любая команда принимает буквы, цифры, F1–F24, стрелки, именованные клавиши
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code>...) и символьные клавиши
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — везде одинаково.</p>
<div class="tip">Не нужно угадывать координаты: наведите курсор и нажмите <b>F8</b>
(меняется в Настройках) — они скопируются в буфер обмена автоматически.</div>

<h3>Автоклик — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>Вместо фиксированного числа нажатий — быстрый клик в течение указанного
времени. Доступно только для <code>LMB</code> и <code>RMB</code> (мышь), для клавиатурных
клавиш используйте обычный <code>tap KEY N</code>.</p>

<h3>Полный список клавиш и кнопок</h3>
<table>
<tr><th>Группа</th><th>Названия</th></tr>
<tr><td>Мышь</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (средняя кнопка)</td></tr>
<tr><td>Стрелки</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Модификаторы</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (и версии с уточнением стороны: <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Служебные</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Функциональные</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Цифровой блок</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Медиа</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Буквы, цифры, символы</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — несколько действий одновременно</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Все команды внутри стартуют в один момент. Точные правила:</p>
<table>
<tr><td>Дубликат клавиши</td><td>Запрещён — сработает даже если клавиша спрятана в переменной (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> центрируется по времени внутри самого длинного <code>hold</code> в блоке</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Стартуют сразу, вместе со всеми остальными</td></tr>
<tr><td>Команды с <code>at</code></td><td>Сначала перемещают курсор, затем выполняют действие</td></tr>
</table>
<p>Например, в <code>together { hold W 2s; tap LMB 5 }</code> пять кликов происходят
точно в середине двухсекундного удержания W, а не в начале.</p>

<h2>Переменные — row и paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 повторов
paff(("intro"*10)*10)     # 100 повторов
paff(hold A 20s)          # команда напрямую, без row</pre>
<p><code>row</code> только объявляет действие под именем — сам по себе не выполняется.
Переменная не может содержать другую переменную — это ошибка.</p>

<h2>text — быстрый набор символов</h2>
<pre>text(Т, е, к, с, т)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Нажимает перечисленные символы по очереди, каждый один раз. Внутри
<code>text(...)</code> можно использовать любые клавиши — буквы, именованные (<code>SPACE</code>,
<code>ENTER</code>) и символьные.</p>

<h2>ram — сценарий в несколько нажатий</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Блоки выполняются по очереди при каждом новом нажатии клавиши запуска: первое
нажатие — <code>ram1</code>, второе — <code>ram2</code>, и так далее, без ограничения по числу блоков.
Клавиша Стоп (по умолчанию <code>F7</code>) сбрасывает счётчик — следующий запуск
снова начнётся с <code>ram1</code>.</p>

<h2>Комментарии и пустые строки</h2>
<p><code>#</code> делает весь текст после себя комментарием: <code>hold W 1s # держим W</code>.
Пустые строки пропускаются без задержки.</p>

<h2>Автоматическая пауза</h2>
<p>Между любыми двумя последовательными командами (не внутри <code>together</code> —
там всё одновременно) программа сама выдерживает паузу 0.01 секунды — защита от
слишком быстрых, слипающихся друг с другом нажатий. Отдельно вставлять
<code>wait 0.01s</code> не нужно, это уже учтено и в расчёте времени выполнения.</p>

<h2>Создание и переименование скриптов</h2>
<p>«Новый скрипт» открывает окошко для названия прямо внутри программы (отдельное
окно не открывается). Название не может содержать пробелы — если они есть,
поле подсветится и появится подсказка об ошибке; уберите пробелы (например,
подчёркиванием) и попробуйте снова.</p>

<h2>Три точки — дополнительные действия</h2>
<p>Кнопка с тремя точками рядом с «Запустить»/«Остановить» открывает: <b>Сохранить</b>,
<b>Сохранить как...</b>, <b>Закрыть вкладку</b> и <b>Вкл/выкл дополнительные бинды</b> —
последнее временно отключает горячие клавиши, назначенные отдельным скриптам
в Настройках (общие клавиши Запуска/Стопа/Захвата продолжают работать).</p>

<h2>Настройки</h2>
<table>
<tr><td>Язык</td><td>8 языков интерфейса, применяется сразу</td></tr>
<tr><td>Размер интерфейса</td><td>80–150% — масштабирует весь интерфейс вместе с редактором</td></tr>
<tr><td>Папка со скриптами</td><td>Кнопка «Открыть папку» — открывает папку с вашими скриптами</td></tr>
<tr><td>Горячие клавиши</td><td>Запуск (<code>F6</code>), Стоп (<code>F7</code>), Захват координат (<code>F8</code>), Вкл/выкл дополнительные бинды</td></tr>
<tr><td>Сбросить настройки</td><td>Возвращает всё к значениям по умолчанию. Сохранённые скрипты не трогает</td></tr>
</table>

<h2>Настройки отдельного скрипта</h2>
<p>Кнопка с шестерёнкой справа от «+» — настройки только для скрипта в текущей вкладке.</p>
<table>
<tr><td>Горячая клавиша</td><td>Своя клавиша для этого скрипта. Работает, даже если скрипт не открыт</td></tr>
<tr><td>Отключить управление</td><td>Блокирует клавиатуру и мышь, пока скрипт работает. Клавиша Стоп действует всегда</td></tr>
<tr><td>Скорость выполнения</td><td>Пауза, которую программа сама вставляет после каждой команды</td></tr>
<tr><td>Скорость движения мыши</td><td>0 — курсор плавно едет к точке, 30 — мгновенно</td></tr>
<tr><td>Скорость действий</td><td>Пауза между повторными нажатиями в <code>tap</code></td></tr>
</table>

<h2>Вкладки и поиск</h2>
<p>Можно держать открытыми сразу несколько скриптов — каждый в своей вкладке
(кнопка «+» рядом с вкладками создаёт новую, крестик на вкладке — закрывает).
Строка поиска сверху ищет точное совпадение текста в коде текущей вкладки:
начните печатать, а <code>Enter</code> переходит к следующему совпадению.</p>

<hr>

<h2>Шпаргалка</h2>
<table>
<tr><th>Хочу...</th><th>Пишу так</th></tr>
<tr><td>Удержать / нажать N раз</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Подождать</td><td><code>wait 1s</code></td></tr>
<tr><td>Переместить курсор</td><td><code>move "X,Y"</code></td></tr>
<tr><td>Клик в точке</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Назвать и позвать действие</td><td><code>row имя = ...</code> / <code>paff("имя")</code></td></tr>
<tr><td>Повторить именованное действие</td><td><code>paff("имя"*10)</code></td></tr>
<tr><td>Сделать несколько действий вместе</td><td><code>together { ... }</code></td></tr>
<tr><td>Быстро напечатать текст</td><td><code>text(Т, е, к, с, т)</code></td></tr>
<tr><td>Сценарий в несколько нажатий</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_EN = """
<h2>Basic commands</h2>
<table>
<tr><th>Command</th><th>What it does</th></tr>
<tr><td><code>hold W 20s</code></td><td>Hold the W key down for 20 seconds</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Press Space 20 times in a row</td></tr>
<tr><td><code>wait 1.5s</code></td><td>Wait 1.5 seconds</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Instantly move the cursor to a point</td></tr>
</table>
<p>The letter <code>s</code> after the number is optional — <code>hold W 20</code> and
<code>hold W 20s</code> behave identically, but <code>s</code> reads more naturally.</p>

<h2>Keys and coordinates</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Move there and click 20 times</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Move there and hold the right button 0.5s</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Works for any key, not just the mouse</td></tr>
</table>
<p>Any command accepts letters, digits, F1–F24, arrow keys, named keys
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code>...) and symbol keys
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — the same rules everywhere.</p>
<div class="tip">No need to guess coordinates: hover the cursor and press <b>F8</b>
(changeable in Settings) — they're copied to the clipboard automatically.</div>

<h3>Auto-click — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>Instead of a fixed number of presses — rapid clicking for the given
duration. Available only for <code>LMB</code> and <code>RMB</code> (mouse); for keyboard
keys use the regular <code>tap KEY N</code>.</p>

<h3>Full key and button reference</h3>
<table>
<tr><th>Group</th><th>Names</th></tr>
<tr><td>Mouse</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (middle button)</td></tr>
<tr><td>Arrows</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Modifiers</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (plus side-specific <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Utility</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Function</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Numpad</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Media</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Letters, digits, symbols</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — several actions at once</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Every command inside starts at the same moment. Exact rules:</p>
<table>
<tr><td>Duplicate key</td><td>Not allowed — caught even if hidden inside a variable (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> is time-centered inside the longest <code>hold</code> in the block</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Start immediately, alongside everything else</td></tr>
<tr><td>Commands with <code>at</code></td><td>Move the cursor first, then perform the action</td></tr>
</table>
<p>For example, in <code>together { hold W 2s; tap LMB 5 }</code> the five clicks happen
exactly in the middle of the two-second hold, not at the start.</p>

<h2>Variables — row and paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 repeats
paff(("intro"*10)*10)     # 100 repeats
paff(hold A 20s)          # a command directly, no row needed</pre>
<p><code>row</code> only declares a named action — it never runs by itself.
A variable can't contain another variable — that's an error.</p>

<h2>text — quickly type characters</h2>
<pre>text(H, e, l, l, o)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Presses the listed characters in order, once each. Inside <code>text(...)</code>
you can use any key — letters, named keys (<code>SPACE</code>, <code>ENTER</code>), and symbol keys.</p>

<h2>ram — a script in several presses</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Blocks run in order on each new press of the run hotkey: the first press runs
<code>ram1</code>, the second runs <code>ram2</code>, and so on — any number of blocks is allowed.
The Stop hotkey (default <code>F7</code>) resets the counter — the next run starts
from <code>ram1</code> again.</p>

<h2>Comments and blank lines</h2>
<p><code>#</code> turns the rest of the line into a comment: <code>hold W 1s # holding W</code>.
Blank lines are simply skipped, with no delay at all.</p>

<h2>Automatic pause</h2>
<p>Between any two sequential commands (not inside <code>together</code> — that's
still fully simultaneous) the app automatically leaves a 0.01 second pause — protecting
against key/mouse events landing too close together. A separate <code>wait 0.01s</code>
isn't needed — this is already factored into the time estimate too.</p>

<h2>Creating and naming scripts</h2>
<p>"New script" opens a small naming card right inside the app window — it never opens
a separate popup window. The name can't contain spaces; if it does, the field is
highlighted with an inline error. Remove the spaces (an underscore works well) and
try again.</p>

<h2>The three-dot button — more actions</h2>
<p>The three-dot button next to Run/Stop opens: <b>Save</b>, <b>Save as...</b>,
<b>Close tab</b>, and <b>Toggle additional binds</b> — the last one temporarily
disables the hotkeys assigned to individual scripts in Settings (the global
Run/Stop/Capture hotkeys keep working).</p>

<h2>Settings</h2>
<table>
<tr><td>Language</td><td>8 interface languages, applied instantly</td></tr>
<tr><td>Interface size</td><td>80–150% — scales the whole interface, editor included</td></tr>
<tr><td>Scripts folder</td><td>An &ldquo;Open folder&rdquo; button that opens the folder holding your scripts</td></tr>
<tr><td>Hotkeys</td><td>Run (<code>F6</code>), Stop (<code>F7</code>), Capture coordinates (<code>F8</code>), toggle additional binds</td></tr>
<tr><td>Reset settings</td><td>Restores every default. Leaves your saved scripts alone</td></tr>
</table>

<h2>Per-script settings</h2>
<p>The gear button to the right of &ldquo;+&rdquo; &mdash; settings for the script in the current tab only.</p>
<table>
<tr><td>Hotkey</td><td>A key just for this script. Fires even when the script isn't open</td></tr>
<tr><td>Block input</td><td>Locks the keyboard and mouse while it runs. Stop always works</td></tr>
<tr><td>Execution speed</td><td>The pause the app inserts after every command on its own</td></tr>
<tr><td>Mouse move speed</td><td>0 &mdash; the cursor glides to the point, 30 &mdash; instant</td></tr>
<tr><td>Action speed</td><td>The pause between repeated presses in <code>tap</code></td></tr>
</table>

<h2>Tabs and search</h2>
<p>You can keep several scripts open at once, each in its own tab (the "+"
button next to the tabs opens a new one; the small × on a tab closes it). The
search box at the top looks for an exact text match in the current tab's code
as you type; press <code>Enter</code> to jump to the next match.</p>

<hr>

<h2>Cheat sheet</h2>
<table>
<tr><th>I want to...</th><th>I write</th></tr>
<tr><td>Hold / tap N times</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Wait</td><td><code>wait 1s</code></td></tr>
<tr><td>Move the cursor</td><td><code>move "X,Y"</code></td></tr>
<tr><td>Click at a point</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Name and call an action</td><td><code>row name = ...</code> / <code>paff("name")</code></td></tr>
<tr><td>Repeat a named action</td><td><code>paff("name"*10)</code></td></tr>
<tr><td>Do several things together</td><td><code>together { ... }</code></td></tr>
<tr><td>Quickly type text</td><td><code>text(H, e, l, l, o)</code></td></tr>
<tr><td>A script in several presses</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_UK = """
<h2>Основні команди</h2>
<table>
<tr><th>Команда</th><th>Що робить</th></tr>
<tr><td><code>hold W 20s</code></td><td>Утримувати клавішу W 20 секунд</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Натиснути пробіл 20 разів поспіль</td></tr>
<tr><td><code>wait 1.5s</code></td><td>Почекати 1.5 секунди</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Миттєво перемістити курсор у точку</td></tr>
</table>
<p>Буква <code>s</code> після числа необов'язкова — <code>hold W 20</code> і <code>hold W 20s</code>
працюють однаково, але з часом код із <code>s</code> читати зручніше.</p>

<h2>Клавіші та координати</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Переміститися в точку і клацнути 20 разів</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Переміститися і утримувати ПКМ 0.5с</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Працює для будь-якої клавіші, не тільки миші</td></tr>
</table>
<p>Будь-яка команда приймає літери, цифри, F1–F24, стрілки, іменовані клавіші
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code>...) і символьні клавіші
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — однаково скрізь.</p>
<div class="tip">Не потрібно вгадувати координати: наведіть курсор і натисніть <b>F8</b>
(змінюється в Налаштуваннях) — вони скопіюються в буфер обміну автоматично.</div>

<h3>Автоклік — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>Замість фіксованої кількості натискань — швидкий клік протягом вказаного
часу. Доступно лише для <code>LMB</code> і <code>RMB</code> (миша), для клавіатурних
клавіш використовуйте звичайний <code>tap KEY N</code>.</p>

<h3>Повний список клавіш і кнопок</h3>
<table>
<tr><th>Група</th><th>Назви</th></tr>
<tr><td>Миша</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (середня кнопка)</td></tr>
<tr><td>Стрілки</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Модифікатори</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (і версії з уточненням боку: <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Службові</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Функціональні</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Цифровий блок</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Медіа</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Літери, цифри, символи</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — кілька дій одночасно</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Усі команди всередині стартують в один момент. Точні правила:</p>
<table>
<tr><td>Дублікат клавіші</td><td>Заборонено — спрацює, навіть якщо клавіша схована в змінній (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> центрується за часом усередині найдовшого <code>hold</code> у блоці</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Стартують одразу, разом з усім іншим</td></tr>
<tr><td>Команди з <code>at</code></td><td>Спочатку переміщують курсор, потім виконують дію</td></tr>
</table>
<p>Наприклад, у <code>together { hold W 2s; tap LMB 5 }</code> п'ять кліків відбуваються
точно посередині дворесекундного утримання W, а не на початку.</p>

<h2>Змінні — row і paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 повторів
paff(("intro"*10)*10)     # 100 повторів
paff(hold A 20s)          # команда напряму, без row</pre>
<p><code>row</code> лише оголошує дію під ім'ям — сама по собі не виконується.
Змінна не може містити іншу змінну — це помилка.</p>

<h2>text — швидкий набір символів</h2>
<pre>text(Т, е, к, с, т)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Натискає перелічені символи по черзі, кожен один раз. Усередині
<code>text(...)</code> можна використовувати будь-які клавіші — літери, іменовані (<code>SPACE</code>,
<code>ENTER</code>) і символьні.</p>

<h2>ram — сценарій у кілька натискань</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Блоки виконуються по черзі при кожному новому натисканні клавіші запуску: перше
натискання — <code>ram1</code>, друге — <code>ram2</code>, і так далі, без обмеження за кількістю блоків.
Клавіша Стоп (за замовчуванням <code>F7</code>) скидає лічильник — наступний запуск
знову почнеться з <code>ram1</code>.</p>

<h2>Коментарі та порожні рядки</h2>
<p><code>#</code> робить весь текст після себе коментарем: <code>hold W 1s # тримаємо W</code>.
Порожні рядки пропускаються без затримки.</p>

<h2>Автоматична пауза</h2>
<p>Між будь-якими двома послідовними командами (не всередині <code>together</code> —
там усе одночасно) програма сама витримує паузу 0.01 секунди — захист від
надто швидких, злиплих одне з одним натискань. Окремо вставляти
<code>wait 0.01s</code> не потрібно, це вже враховано і в розрахунку часу виконання.</p>

<h2>Створення і перейменування скриптів</h2>
<p>«Новий скрипт» відкриває віконце для назви прямо всередині програми (окреме
вікно не відкривається). Назва не може містити пробілів — якщо вони є,
поле підсвітиться і з'явиться підказка про помилку; приберіть пробіли (наприклад,
підкресленням) і спробуйте знову.</p>

<h2>Три крапки — додаткові дії</h2>
<p>Кнопка з трьома крапками поруч із «Запустити»/«Зупинити» відкриває: <b>Зберегти</b>,
<b>Зберегти як...</b>, <b>Закрити вкладку</b> і <b>Увімк/вимк додаткові біндинги</b> —
останнє тимчасово вимикає гарячі клавіші, призначені окремим скриптам
у Налаштуваннях (загальні клавіші Запуску/Стопу/Захоплення продовжують працювати).</p>

<h2>Налаштування</h2>
<table>
<tr><td>Мова</td><td>8 мов інтерфейсу, застосовується одразу</td></tr>
<tr><td>Розмір інтерфейсу</td><td>80–150% — масштабує весь інтерфейс разом з редактором</td></tr>
<tr><td>Тека зі скриптами</td><td>Кнопка «Відкрити теку» — відкриває теку з вашими скриптами</td></tr>
<tr><td>Гарячі клавіші</td><td>Запуск (<code>F6</code>), Стоп (<code>F7</code>), Захоплення координат (<code>F8</code>), Увімк/вимк додаткові біндинги</td></tr>
<tr><td>Скинути налаштування</td><td>Повертає все до значень за замовчуванням. Збережені скрипти не чіпає</td></tr>
</table>

<h2>Налаштування окремого скрипта</h2>
<p>Кнопка із шестернею праворуч від «+» — налаштування лише для скрипта в поточній вкладці.</p>
<table>
<tr><td>Гаряча клавіша</td><td>Власна клавіша для цього скрипта. Працює, навіть якщо скрипт не відкритий</td></tr>
<tr><td>Вимкнути керування</td><td>Блокує клавіатуру й мишу, поки скрипт працює. Клавіша Стоп діє завжди</td></tr>
<tr><td>Швидкість виконання</td><td>Пауза, яку програма сама вставляє після кожної команди</td></tr>
<tr><td>Швидкість руху миші</td><td>0 — курсор плавно їде до точки, 30 — миттєво</td></tr>
<tr><td>Швидкість дій</td><td>Пауза між повторними натисканнями в <code>tap</code></td></tr>
</table>

<h2>Вкладки і пошук</h2>
<p>Можна тримати відкритими одразу кілька скриптів — кожен у своїй вкладці
(кнопка «+» поруч із вкладками створює нову, хрестик на вкладці — закриває).
Рядок пошуку зверху шукає точний збіг тексту в коді поточної вкладки:
почніть друкувати, а <code>Enter</code> переходить до наступного збігу.</p>

<hr>

<h2>Шпаргалка</h2>
<table>
<tr><th>Хочу...</th><th>Пишу так</th></tr>
<tr><td>Утримати / натиснути N разів</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Почекати</td><td><code>wait 1s</code></td></tr>
<tr><td>Перемістити курсор</td><td><code>move "X,Y"</code></td></tr>
<tr><td>Клік у точці</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Назвати і викликати дію</td><td><code>row ім'я = ...</code> / <code>paff("ім'я")</code></td></tr>
<tr><td>Повторити іменовану дію</td><td><code>paff("ім'я"*10)</code></td></tr>
<tr><td>Зробити кілька дій разом</td><td><code>together { ... }</code></td></tr>
<tr><td>Швидко надрукувати текст</td><td><code>text(Т, е, к, с, т)</code></td></tr>
<tr><td>Сценарій у кілька натискань</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_ES = """
<h2>Comandos básicos</h2>
<table>
<tr><th>Comando</th><th>Qué hace</th></tr>
<tr><td><code>hold W 20s</code></td><td>Mantener pulsada la tecla W durante 20 segundos</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Pulsar espacio 20 veces seguidas</td></tr>
<tr><td><code>wait 1.5s</code></td><td>Esperar 1.5 segundos</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Mover el cursor a un punto al instante</td></tr>
</table>
<p>La letra <code>s</code> tras el número es opcional — <code>hold W 20</code> y
<code>hold W 20s</code> funcionan igual, pero <code>s</code> se lee mejor con el tiempo.</p>

<h2>Teclas y coordenadas</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Moverse al punto y hacer clic 20 veces</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Moverse y mantener el botón derecho 0.5s</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Funciona con cualquier tecla, no solo el ratón</td></tr>
</table>
<p>Cualquier comando acepta letras, dígitos, F1–F24, flechas, teclas con nombre
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code>...) y teclas de símbolo
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — las mismas reglas en todas partes.</p>
<div class="tip">No hace falta adivinar las coordenadas: pasa el cursor y pulsa <b>F8</b>
(se cambia en Ajustes) — se copian al portapapeles automáticamente.</div>

<h3>Clic automático — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>En lugar de un número fijo de pulsaciones — clics rápidos durante el tiempo
indicado. Disponible solo para <code>LMB</code> y <code>RMB</code> (ratón); para las teclas
del teclado usa el <code>tap KEY N</code> normal.</p>

<h3>Referencia completa de teclas y botones</h3>
<table>
<tr><th>Grupo</th><th>Nombres</th></tr>
<tr><td>Ratón</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (botón central)</td></tr>
<tr><td>Flechas</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Modificadores</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (y variantes por lado: <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Utilidad</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Función</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Numérico</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Multimedia</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Letras, dígitos, símbolos</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — varias acciones a la vez</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Todos los comandos dentro empiezan en el mismo instante. Reglas exactas:</p>
<table>
<tr><td>Tecla duplicada</td><td>No permitido — se detecta incluso si la tecla está oculta en una variable (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> se centra en el tiempo dentro del <code>hold</code> más largo del bloque</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Empiezan de inmediato, junto con todo lo demás</td></tr>
<tr><td>Comandos con <code>at</code></td><td>Primero mueven el cursor, luego ejecutan la acción</td></tr>
</table>
<p>Por ejemplo, en <code>together { hold W 2s; tap LMB 5 }</code> los cinco clics ocurren
justo en la mitad de los dos segundos de <code>hold</code>, no al principio.</p>

<h2>Variables — row y paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 repeticiones
paff(("intro"*10)*10)     # 100 repeticiones
paff(hold A 20s)          # un comando directo, sin row</pre>
<p><code>row</code> solo declara una acción con nombre — nunca se ejecuta por sí sola.
Una variable no puede contener otra variable — eso es un error.</p>

<h2>text — escribir caracteres rápidamente</h2>
<pre>text(H, e, l, l, o)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Pulsa los caracteres indicados en orden, una vez cada uno. Dentro de
<code>text(...)</code> puedes usar cualquier tecla — letras, teclas con nombre (<code>SPACE</code>,
<code>ENTER</code>) y teclas de símbolo.</p>

<h2>ram — un script en varias pulsaciones</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Los bloques se ejecutan en orden con cada nueva pulsación de la tecla de ejecución: la primera
pulsación ejecuta <code>ram1</code>, la segunda <code>ram2</code>, y así sucesivamente — sin límite de bloques.
La tecla Detener (por defecto <code>F7</code>) reinicia el contador — la siguiente ejecución empieza
de nuevo desde <code>ram1</code>.</p>

<h2>Comentarios y líneas en blanco</h2>
<p><code>#</code> convierte el resto de la línea en un comentario: <code>hold W 1s # manteniendo W</code>.
Las líneas en blanco simplemente se omiten, sin ningún retraso.</p>

<h2>Pausa automática</h2>
<p>Entre dos comandos secuenciales cualesquiera (no dentro de <code>together</code> — ahí
todo sigue siendo simultáneo) la aplicación deja automáticamente una pausa de 0.01 segundos — para
evitar que las pulsaciones de teclas o ratón lleguen demasiado juntas. No hace falta
añadir un <code>wait 0.01s</code> aparte — ya se tiene en cuenta también en la estimación de tiempo.</p>

<h2>Crear y nombrar scripts</h2>
<p>«Nuevo script» abre una pequeña tarjeta para el nombre dentro de la propia ventana — nunca
abre una ventana emergente aparte. El nombre no puede contener espacios; si los tiene, el
campo se resalta con un error en línea. Quita los espacios (un guion bajo funciona bien)
e inténtalo de nuevo.</p>

<h2>El botón de los tres puntos — más acciones</h2>
<p>El botón de los tres puntos junto a Ejecutar/Detener abre: <b>Guardar</b>,
<b>Guardar como...</b>, <b>Cerrar pestaña</b> y <b>Activar/desactivar atajos adicionales</b> —
esto último desactiva temporalmente los atajos asignados a scripts individuales
en Ajustes (los atajos globales de Ejecutar/Detener/Capturar siguen funcionando).</p>

<h2>Ajustes</h2>
<table>
<tr><td>Idioma</td><td>8 idiomas de interfaz, se aplica al instante</td></tr>
<tr><td>Tamaño de la interfaz</td><td>80–150% — escala toda la interfaz, incluido el editor</td></tr>
<tr><td>Carpeta de scripts</td><td>Un botón «Abrir carpeta» que abre la carpeta con tus scripts</td></tr>
<tr><td>Atajos</td><td>Ejecutar (<code>F6</code>), Detener (<code>F7</code>), Capturar coordenadas (<code>F8</code>), activar/desactivar atajos adicionales</td></tr>
<tr><td>Restablecer ajustes</td><td>Restaura todos los valores por defecto. No toca tus scripts guardados</td></tr>
</table>

<h2>Ajustes por script</h2>
<p>El botón del engranaje a la derecha de «+» — ajustes solo para el script de la pestaña actual.</p>
<table>
<tr><td>Atajo</td><td>Una tecla solo para este script. Funciona aunque el script no esté abierto</td></tr>
<tr><td>Bloquear entrada</td><td>Bloquea el teclado y el ratón mientras se ejecuta. Detener siempre funciona</td></tr>
<tr><td>Velocidad de ejecución</td><td>La pausa que la app inserta por su cuenta tras cada comando</td></tr>
<tr><td>Velocidad del ratón</td><td>0 — el cursor se desliza hasta el punto, 30 — instantáneo</td></tr>
<tr><td>Velocidad de acciones</td><td>La pausa entre pulsaciones repetidas en <code>tap</code></td></tr>
</table>

<h2>Pestañas y búsqueda</h2>
<p>Puedes mantener varios scripts abiertos a la vez, cada uno en su propia pestaña (el botón
«+» junto a las pestañas abre una nueva; la pequeña × en una pestaña la cierra). El
cuadro de búsqueda de arriba busca una coincidencia exacta de texto en el código de la pestaña
actual mientras escribes; pulsa <code>Enter</code> para ir a la siguiente coincidencia.</p>

<hr>

<h2>Chuleta</h2>
<table>
<tr><th>Quiero...</th><th>Escribo</th></tr>
<tr><td>Mantener / pulsar N veces</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Esperar</td><td><code>wait 1s</code></td></tr>
<tr><td>Mover el cursor</td><td><code>move "X,Y"</code></td></tr>
<tr><td>Clic en un punto</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Nombrar y llamar a una acción</td><td><code>row nombre = ...</code> / <code>paff("nombre")</code></td></tr>
<tr><td>Repetir una acción con nombre</td><td><code>paff("nombre"*10)</code></td></tr>
<tr><td>Hacer varias cosas juntas</td><td><code>together { ... }</code></td></tr>
<tr><td>Escribir texto rápidamente</td><td><code>text(H, e, l, l, o)</code></td></tr>
<tr><td>Un script en varias pulsaciones</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_FR = """
<h2>Commandes de base</h2>
<table>
<tr><th>Commande</th><th>Ce qu'elle fait</th></tr>
<tr><td><code>hold W 20s</code></td><td>Maintenir la touche W pendant 20 secondes</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Appuyer sur espace 20 fois de suite</td></tr>
<tr><td><code>wait 1.5s</code></td><td>Attendre 1.5 seconde</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Déplacer instantanément le curseur vers un point</td></tr>
</table>
<p>La lettre <code>s</code> après le nombre est facultative — <code>hold W 20</code> et
<code>hold W 20s</code> fonctionnent de la même façon, mais <code>s</code> se lit plus naturellement.</p>

<h2>Touches et coordonnées</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Se déplacer au point et cliquer 20 fois</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Se déplacer et maintenir le bouton droit 0.5s</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Fonctionne avec n'importe quelle touche, pas seulement la souris</td></tr>
</table>
<p>Toute commande accepte les lettres, chiffres, F1–F24, flèches, touches nommées
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code>...) et touches symboles
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — les mêmes règles partout.</p>
<div class="tip">Pas besoin de deviner les coordonnées : survolez avec le curseur et appuyez sur <b>F8</b>
(modifiable dans les Paramètres) — elles sont copiées automatiquement dans le presse-papiers.</div>

<h3>Clic automatique — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>Au lieu d'un nombre fixe de pressions — un clic rapide pendant la durée
indiquée. Disponible uniquement pour <code>LMB</code> et <code>RMB</code> (souris) ; pour les touches
du clavier, utilisez le <code>tap KEY N</code> habituel.</p>

<h3>Référence complète des touches et boutons</h3>
<table>
<tr><th>Groupe</th><th>Noms</th></tr>
<tr><td>Souris</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (bouton du milieu)</td></tr>
<tr><td>Flèches</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Modificateurs</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (plus les variantes par côté : <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Utilitaires</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Fonction</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Pavé numérique</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Média</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Lettres, chiffres, symboles</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — plusieurs actions à la fois</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Toutes les commandes à l'intérieur démarrent au même instant. Règles précises :</p>
<table>
<tr><td>Touche dupliquée</td><td>Interdit — détecté même si la touche est cachée dans une variable (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> est centré dans le temps à l'intérieur du plus long <code>hold</code> du bloc</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Démarrent immédiatement, avec tout le reste</td></tr>
<tr><td>Commandes avec <code>at</code></td><td>Déplacent d'abord le curseur, puis exécutent l'action</td></tr>
</table>
<p>Par exemple, dans <code>together { hold W 2s; tap LMB 5 }</code>, les cinq clics se produisent
exactement au milieu des deux secondes de <code>hold</code>, pas au début.</p>

<h2>Variables — row et paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 répétitions
paff(("intro"*10)*10)     # 100 répétitions
paff(hold A 20s)          # une commande directement, sans row</pre>
<p><code>row</code> ne fait que déclarer une action nommée — elle ne s'exécute jamais toute seule.
Une variable ne peut pas contenir une autre variable — c'est une erreur.</p>

<h2>text — taper des caractères rapidement</h2>
<pre>text(H, e, l, l, o)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Appuie sur les caractères listés dans l'ordre, une fois chacun. À l'intérieur de
<code>text(...)</code>, vous pouvez utiliser n'importe quelle touche — lettres, touches nommées (<code>SPACE</code>,
<code>ENTER</code>) et touches symboles.</p>

<h2>ram — un script en plusieurs pressions</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Les blocs s'exécutent dans l'ordre à chaque nouvelle pression de la touche d'exécution : la première
pression exécute <code>ram1</code>, la deuxième <code>ram2</code>, et ainsi de suite — sans limite de blocs.
La touche Stop (par défaut <code>F7</code>) réinitialise le compteur — la prochaine exécution repart
de <code>ram1</code>.</p>

<h2>Commentaires et lignes vides</h2>
<p><code>#</code> transforme le reste de la ligne en commentaire : <code>hold W 1s # on maintient W</code>.
Les lignes vides sont simplement ignorées, sans aucun délai.</p>

<h2>Pause automatique</h2>
<p>Entre deux commandes séquentielles quelconques (pas à l'intérieur d'un <code>together</code> — là
tout reste simultané), l'application laisse automatiquement une pause de 0.01 seconde — pour
éviter que des événements clavier/souris n'arrivent trop rapprochés. Pas besoin d'ajouter
un <code>wait 0.01s</code> séparé — c'est déjà pris en compte dans l'estimation du temps.</p>

<h2>Créer et nommer des scripts</h2>
<p>« Nouveau script » ouvre une petite carte de saisie du nom directement dans la fenêtre — jamais
une fenêtre popup séparée. Le nom ne peut pas contenir d'espaces ; s'il en contient, le
champ est mis en évidence avec une erreur en ligne. Retirez les espaces (un tiret bas fonctionne bien)
et réessayez.</p>

<h2>Le bouton à trois points — plus d'actions</h2>
<p>Le bouton à trois points à côté de Exécuter/Stop ouvre : <b>Enregistrer</b>,
<b>Enregistrer sous...</b>, <b>Fermer l'onglet</b> et <b>Activer/désactiver les raccourcis supplémentaires</b> —
ce dernier désactive temporairement les raccourcis assignés aux scripts individuels
dans les Paramètres (les raccourcis globaux Exécuter/Stop/Capturer continuent de fonctionner).</p>

<h2>Paramètres</h2>
<table>
<tr><td>Langue</td><td>8 langues d'interface, appliquée immédiatement</td></tr>
<tr><td>Taille de l'interface</td><td>80–150% — met à l'échelle toute l'interface, éditeur compris</td></tr>
<tr><td>Dossier des scripts</td><td>Un bouton « Ouvrir le dossier » qui ouvre le dossier de vos scripts</td></tr>
<tr><td>Raccourcis</td><td>Exécuter (<code>F6</code>), Arrêter (<code>F7</code>), Capturer les coordonnées (<code>F8</code>), activer/désactiver les raccourcis supplémentaires</td></tr>
<tr><td>Réinitialiser</td><td>Restaure toutes les valeurs par défaut. Ne touche pas à vos scripts enregistrés</td></tr>
</table>

<h2>Paramètres par script</h2>
<p>Le bouton engrenage à droite du « + » — paramètres du script de l'onglet courant uniquement.</p>
<table>
<tr><td>Raccourci</td><td>Une touche propre à ce script. Fonctionne même si le script n'est pas ouvert</td></tr>
<tr><td>Bloquer la saisie</td><td>Verrouille clavier et souris pendant l'exécution. Arrêter fonctionne toujours</td></tr>
<tr><td>Vitesse d'exécution</td><td>La pause que l'app insère d'elle-même après chaque commande</td></tr>
<tr><td>Vitesse de la souris</td><td>0 — le curseur glisse jusqu'au point, 30 — instantané</td></tr>
<tr><td>Vitesse des actions</td><td>La pause entre pressions répétées dans <code>tap</code></td></tr>
</table>

<h2>Onglets et recherche</h2>
<p>Vous pouvez garder plusieurs scripts ouverts en même temps, chacun dans son propre onglet (le bouton
« + » à côté des onglets en ouvre un nouveau ; le petit × sur un onglet le ferme). La
zone de recherche en haut cherche une correspondance exacte de texte dans le code de l'onglet
actuel au fur et à mesure que vous tapez ; appuyez sur <code>Entrée</code> pour passer à la correspondance suivante.</p>

<hr>

<h2>Aide-mémoire</h2>
<table>
<tr><th>Je veux...</th><th>J'écris</th></tr>
<tr><td>Maintenir / appuyer N fois</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Attendre</td><td><code>wait 1s</code></td></tr>
<tr><td>Déplacer le curseur</td><td><code>move "X,Y"</code></td></tr>
<tr><td>Cliquer à un point</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Nommer et appeler une action</td><td><code>row nom = ...</code> / <code>paff("nom")</code></td></tr>
<tr><td>Répéter une action nommée</td><td><code>paff("nom"*10)</code></td></tr>
<tr><td>Faire plusieurs choses ensemble</td><td><code>together { ... }</code></td></tr>
<tr><td>Taper du texte rapidement</td><td><code>text(H, e, l, l, o)</code></td></tr>
<tr><td>Un script en plusieurs pressions</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_DE = """
<h2>Grundlegende Befehle</h2>
<table>
<tr><th>Befehl</th><th>Was er tut</th></tr>
<tr><td><code>hold W 20s</code></td><td>Die Taste W 20 Sekunden lang gedrückt halten</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Leertaste 20 Mal hintereinander drücken</td></tr>
<tr><td><code>wait 1.5s</code></td><td>1.5 Sekunden warten</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Cursor sofort an einen Punkt bewegen</td></tr>
</table>
<p>Der Buchstabe <code>s</code> nach der Zahl ist optional — <code>hold W 20</code> und
<code>hold W 20s</code> verhalten sich identisch, aber mit <code>s</code> liest sich der Code natürlicher.</p>

<h2>Tasten und Koordinaten</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Zum Punkt bewegen und 20 Mal klicken</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Bewegen und die rechte Maustaste 0.5s halten</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Funktioniert mit jeder Taste, nicht nur der Maus</td></tr>
</table>
<p>Jeder Befehl akzeptiert Buchstaben, Ziffern, F1–F24, Pfeiltasten, benannte Tasten
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code> …) und Symboltasten
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — überall dieselben Regeln.</p>
<div class="tip">Koordinaten müssen nicht erraten werden: Cursor darüberhalten und <b>F8</b> drücken
(änderbar in den Einstellungen) — sie werden automatisch in die Zwischenablage kopiert.</div>

<h3>Auto-Klick — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>Statt einer festen Anzahl von Klicks — schnelles Klicken für die angegebene
Dauer. Nur für <code>LMB</code> und <code>RMB</code> (Maus) verfügbar; für Tastaturtasten
den normalen <code>tap KEY N</code> verwenden.</p>

<h3>Vollständige Tasten- und Tastenreferenz</h3>
<table>
<tr><th>Gruppe</th><th>Namen</th></tr>
<tr><td>Maus</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (mittlere Taste)</td></tr>
<tr><td>Pfeile</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Modifikatoren</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (sowie seitenspezifisch: <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Funktional</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Funktionstasten</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Nummernblock</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Medien</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Buchstaben, Ziffern, Symbole</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — mehrere Aktionen gleichzeitig</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Alle Befehle darin starten im selben Moment. Genaue Regeln:</p>
<table>
<tr><td>Doppelte Taste</td><td>Nicht erlaubt — wird erkannt, selbst wenn die Taste in einer Variable versteckt ist (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> wird zeitlich in der Mitte des längsten <code>hold</code> im Block zentriert</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Starten sofort, zusammen mit allem anderen</td></tr>
<tr><td>Befehle mit <code>at</code></td><td>Bewegen zuerst den Cursor, dann führen sie die Aktion aus</td></tr>
</table>
<p>Zum Beispiel passieren bei <code>together { hold W 2s; tap LMB 5 }</code> die fünf Klicks
genau in der Mitte des zweisekündigen <code>hold</code>, nicht am Anfang.</p>

<h2>Variablen — row und paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 Wiederholungen
paff(("intro"*10)*10)     # 100 Wiederholungen
paff(hold A 20s)          # ein Befehl direkt, ohne row</pre>
<p><code>row</code> deklariert nur eine benannte Aktion — sie wird nie von selbst ausgeführt.
Eine Variable kann keine andere Variable enthalten — das ist ein Fehler.</p>

<h2>text — schnell Zeichen eingeben</h2>
<pre>text(H, e, l, l, o)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Drückt die aufgelisteten Zeichen der Reihe nach, jedes einmal. Innerhalb von
<code>text(...)</code> kann jede Taste verwendet werden — Buchstaben, benannte Tasten (<code>SPACE</code>,
<code>ENTER</code>) und Symboltasten.</p>

<h2>ram — ein Skript in mehreren Tastendrücken</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Die Blöcke laufen der Reihe nach bei jedem neuen Drücken der Start-Taste ab: der erste
Druck führt <code>ram1</code> aus, der zweite <code>ram2</code>, und so weiter — beliebig viele Blöcke sind erlaubt.
Die Stopp-Taste (Standard <code>F7</code>) setzt den Zähler zurück — der nächste Start beginnt
wieder bei <code>ram1</code>.</p>

<h2>Kommentare und Leerzeilen</h2>
<p><code>#</code> macht den Rest der Zeile zu einem Kommentar: <code>hold W 1s # W halten</code>.
Leerzeilen werden einfach übersprungen, ganz ohne Verzögerung.</p>

<h2>Automatische Pause</h2>
<p>Zwischen zwei beliebigen aufeinanderfolgenden Befehlen (nicht innerhalb von <code>together</code> —
dort bleibt alles gleichzeitig) legt die App automatisch eine Pause von 0.01 Sekunden ein — als Schutz
davor, dass Tasten-/Mausereignisse zu dicht aufeinanderfolgen. Ein separates
<code>wait 0.01s</code> ist nicht nötig — das ist bereits in der Zeitschätzung berücksichtigt.</p>

<h2>Skripte erstellen und benennen</h2>
<p>„Neues Skript" öffnet eine kleine Namenskarte direkt im Fenster der App — es öffnet sich nie
ein separates Popup-Fenster. Der Name darf keine Leerzeichen enthalten; falls doch, wird das
Feld mit einem Inline-Fehler hervorgehoben. Leerzeichen entfernen (ein Unterstrich funktioniert gut)
und erneut versuchen.</p>

<h2>Die Drei-Punkte-Schaltfläche — weitere Aktionen</h2>
<p>Die Drei-Punkte-Schaltfläche neben Starten/Stopp öffnet: <b>Speichern</b>,
<b>Speichern unter …</b>, <b>Tab schließen</b> und <b>Zusätzliche Tastenkombinationen umschalten</b> —
Letzteres deaktiviert vorübergehend die in den Einstellungen einzelnen Skripten zugewiesenen
Tastenkombinationen (die globalen Start-/Stopp-/Erfassungs-Tastenkombinationen funktionieren weiterhin).</p>

<h2>Einstellungen</h2>
<table>
<tr><td>Sprache</td><td>8 Oberflächensprachen, sofort übernommen</td></tr>
<tr><td>Oberflächengröße</td><td>80–150% — skaliert die gesamte Oberfläche samt Editor</td></tr>
<tr><td>Skriptordner</td><td>Schaltfläche &bdquo;Ordner öffnen&ldquo; — öffnet den Ordner mit Ihren Skripten</td></tr>
<tr><td>Hotkeys</td><td>Start (<code>F6</code>), Stopp (<code>F7</code>), Koordinaten erfassen (<code>F8</code>), zusätzliche Binds ein/aus</td></tr>
<tr><td>Einstellungen zurücksetzen</td><td>Stellt alle Standardwerte wieder her. Gespeicherte Skripte bleiben unberührt</td></tr>
</table>

<h2>Einstellungen pro Skript</h2>
<p>Die Zahnrad-Schaltfläche rechts neben &bdquo;+&ldquo; — Einstellungen nur für das Skript im aktuellen Tab.</p>
<table>
<tr><td>Hotkey</td><td>Eine eigene Taste für dieses Skript. Wirkt auch, wenn es nicht geöffnet ist</td></tr>
<tr><td>Eingabe sperren</td><td>Sperrt Tastatur und Maus während der Ausführung. Stopp wirkt immer</td></tr>
<tr><td>Ausführungsgeschwindigkeit</td><td>Die Pause, die die App nach jedem Befehl selbst einfügt</td></tr>
<tr><td>Mausbewegungsgeschwindigkeit</td><td>0 — der Zeiger gleitet zum Punkt, 30 — sofort</td></tr>
<tr><td>Aktionsgeschwindigkeit</td><td>Die Pause zwischen wiederholten Anschlägen in <code>tap</code></td></tr>
</table>

<h2>Tabs und Suche</h2>
<p>Es können mehrere Skripte gleichzeitig geöffnet sein, jedes in seinem eigenen Tab (der „+"-Button
neben den Tabs öffnet einen neuen; das kleine × auf einem Tab schließt ihn). Das
Suchfeld oben sucht nach einer exakten Textübereinstimmung im Code des aktuellen Tabs,
während man tippt; <code>Eingabe</code> springt zum nächsten Treffer.</p>

<hr>

<h2>Spickzettel</h2>
<table>
<tr><th>Ich möchte …</th><th>Ich schreibe</th></tr>
<tr><td>N-mal halten / drücken</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Warten</td><td><code>wait 1s</code></td></tr>
<tr><td>Cursor bewegen</td><td><code>move "X,Y"</code></td></tr>
<tr><td>An einem Punkt klicken</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Aktion benennen und aufrufen</td><td><code>row name = ...</code> / <code>paff("name")</code></td></tr>
<tr><td>Benannte Aktion wiederholen</td><td><code>paff("name"*10)</code></td></tr>
<tr><td>Mehrere Dinge zusammen tun</td><td><code>together { ... }</code></td></tr>
<tr><td>Schnell Text eingeben</td><td><code>text(H, e, l, l, o)</code></td></tr>
<tr><td>Ein Skript in mehreren Tastendrücken</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_PT = """
<h2>Comandos básicos</h2>
<table>
<tr><th>Comando</th><th>O que faz</th></tr>
<tr><td><code>hold W 20s</code></td><td>Manter a tecla W pressionada por 20 segundos</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>Pressionar espaço 20 vezes seguidas</td></tr>
<tr><td><code>wait 1.5s</code></td><td>Esperar 1.5 segundo</td></tr>
<tr><td><code>move "1200,650"</code></td><td>Mover o cursor instantaneamente para um ponto</td></tr>
</table>
<p>A letra <code>s</code> depois do número é opcional — <code>hold W 20</code> e
<code>hold W 20s</code> funcionam da mesma forma, mas <code>s</code> fica mais natural de ler.</p>

<h2>Teclas e coordenadas</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>Mover até o ponto e clicar 20 vezes</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>Mover e manter o botão direito por 0.5s</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>Funciona para qualquer tecla, não só o mouse</td></tr>
</table>
<p>Qualquer comando aceita letras, dígitos, F1–F24, setas, teclas nomeadas
(<code>SPACE</code>, <code>ENTER</code>, <code>CTRL</code>...) e teclas de símbolo
(<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>) — as mesmas regras em todos os lugares.</p>
<div class="tip">Não é preciso adivinhar coordenadas: passe o cursor e pressione <b>F8</b>
(alterável em Configurações) — elas são copiadas para a área de transferência automaticamente.</div>

<h3>Clique automático — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>Em vez de um número fixo de cliques — cliques rápidos durante o tempo
indicado. Disponível apenas para <code>LMB</code> e <code>RMB</code> (mouse); para teclas
do teclado, use o <code>tap KEY N</code> normal.</p>

<h3>Referência completa de teclas e botões</h3>
<table>
<tr><th>Grupo</th><th>Nomes</th></tr>
<tr><td>Mouse</td><td><code>LMB</code>, <code>RMB</code>, <code>MMB</code> (botão do meio)</td></tr>
<tr><td>Setas</td><td><code>UP</code>, <code>DOWN</code>, <code>LEFT</code>, <code>RIGHT</code></td></tr>
<tr><td>Modificadores</td><td><code>SHIFT</code>, <code>CTRL</code>, <code>ALT</code>, <code>WIN</code> (mais as variantes por lado: <code>LSHIFT</code>/<code>RSHIFT</code>, <code>LCTRL</code>/<code>RCTRL</code>, <code>LALT</code>/<code>RALT</code>)</td></tr>
<tr><td>Utilitárias</td><td><code>TAB</code>, <code>ESC</code>, <code>ENTER</code>, <code>SPACE</code>, <code>BACKSPACE</code>, <code>DELETE</code>, <code>INSERT</code>, <code>HOME</code>, <code>END</code>, <code>PAGEUP</code>, <code>PAGEDOWN</code>, <code>CAPSLOCK</code>, <code>NUMLOCK</code>, <code>SCROLLLOCK</code>, <code>PRINTSCREEN</code>, <code>PAUSE</code>, <code>MENU</code></td></tr>
<tr><td>Função</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>Numérico</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>Mídia</td><td><code>MEDIAPLAY</code>, <code>MEDIANEXT</code>, <code>MEDIAPREV</code>, <code>MEDIASTOP</code>, <code>VOLUMEUP</code>, <code>VOLUMEDOWN</code>, <code>VOLUMEMUTE</code></td></tr>
<tr><td>Letras, dígitos, símbolos</td><td><code>A</code>–<code>Z</code>, <code>0</code>–<code>9</code>, <code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together — várias ações ao mesmo tempo</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>Todos os comandos dentro começam no mesmo instante. Regras exatas:</p>
<table>
<tr><td>Tecla duplicada</td><td>Não permitido — detectado mesmo se a tecla estiver escondida numa variável (<code>row</code>/<code>paff</code>)</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> é centralizado no tempo dentro do <code>hold</code> mais longo do bloco</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>Começam imediatamente, junto com tudo o mais</td></tr>
<tr><td>Comandos com <code>at</code></td><td>Primeiro movem o cursor, depois executam a ação</td></tr>
</table>
<p>Por exemplo, em <code>together { hold W 2s; tap LMB 5 }</code> os cinco cliques acontecem
exatamente na metade dos dois segundos de <code>hold</code>, não no início.</p>

<h2>Variáveis — row e paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 10 repetições
paff(("intro"*10)*10)     # 100 repetições
paff(hold A 20s)          # um comando direto, sem row</pre>
<p><code>row</code> apenas declara uma ação nomeada — nunca é executada sozinha.
Uma variável não pode conter outra variável — isso é um erro.</p>

<h2>text — digitar caracteres rapidamente</h2>
<pre>text(H, e, l, l, o)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>Pressiona os caracteres listados em ordem, um cada vez. Dentro de
<code>text(...)</code> pode usar qualquer tecla — letras, teclas nomeadas (<code>SPACE</code>,
<code>ENTER</code>) e teclas de símbolo.</p>

<h2>ram — um script em várias pressões</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>Os blocos são executados em ordem a cada nova pressão da tecla de execução: a primeira
pressão executa <code>ram1</code>, a segunda <code>ram2</code>, e assim por diante — sem limite de blocos.
A tecla Parar (padrão <code>F7</code>) reinicia o contador — a próxima execução começa
novamente em <code>ram1</code>.</p>

<h2>Comentários e linhas em branco</h2>
<p><code>#</code> transforma o resto da linha num comentário: <code>hold W 1s # segurando W</code>.
Linhas em branco são simplesmente ignoradas, sem nenhum atraso.</p>

<h2>Pausa automática</h2>
<p>Entre quaisquer dois comandos sequenciais (não dentro de <code>together</code> — aí
tudo continua simultâneo), o aplicativo deixa automaticamente uma pausa de 0.01 segundo — protegendo
contra eventos de tecla/mouse chegando muito próximos. Não é necessário inserir
um <code>wait 0.01s</code> separado — isso já é considerado também na estimativa de tempo.</p>

<h2>Criar e nomear scripts</h2>
<p>«Novo script» abre um pequeno cartão para o nome dentro da própria janela — nunca abre
uma janela pop-up separada. O nome não pode conter espaços; se contiver, o
campo é destacado com um erro inline. Remova os espaços (um sublinhado funciona bem)
e tente novamente.</p>

<h2>O botão de três pontos — mais ações</h2>
<p>O botão de três pontos ao lado de Executar/Parar abre: <b>Salvar</b>,
<b>Salvar como...</b>, <b>Fechar aba</b> e <b>Ativar/desativar atalhos adicionais</b> —
o último desativa temporariamente os atalhos atribuídos a scripts individuais
em Configurações (os atalhos globais de Executar/Parar/Capturar continuam funcionando).</p>

<h2>Definições</h2>
<table>
<tr><td>Idioma</td><td>8 idiomas de interface, aplicado de imediato</td></tr>
<tr><td>Tamanho da interface</td><td>80–150% — dimensiona toda a interface, incluindo o editor</td></tr>
<tr><td>Pasta de scripts</td><td>Um botão «Abrir pasta» que abre a pasta com os seus scripts</td></tr>
<tr><td>Atalhos</td><td>Executar (<code>F6</code>), Parar (<code>F7</code>), Capturar coordenadas (<code>F8</code>), ligar/desligar atalhos adicionais</td></tr>
<tr><td>Repor definições</td><td>Restaura todos os valores predefinidos. Não mexe nos seus scripts guardados</td></tr>
</table>

<h2>Definições por script</h2>
<p>O botão de engrenagem à direita do «+» — definições só para o script do separador atual.</p>
<table>
<tr><td>Atalho</td><td>Uma tecla só para este script. Funciona mesmo com o script fechado</td></tr>
<tr><td>Bloquear entrada</td><td>Bloqueia teclado e rato durante a execução. Parar funciona sempre</td></tr>
<tr><td>Velocidade de execução</td><td>A pausa que a aplicação insere sozinha após cada comando</td></tr>
<tr><td>Velocidade do rato</td><td>0 — o cursor desliza até ao ponto, 30 — instantâneo</td></tr>
<tr><td>Velocidade das ações</td><td>A pausa entre pressões repetidas em <code>tap</code></td></tr>
</table>

<h2>Abas e busca</h2>
<p>Você pode manter vários scripts abertos ao mesmo tempo, cada um em sua própria aba (o botão
«+» ao lado das abas abre uma nova; o pequeno × numa aba a fecha). A
caixa de busca no topo procura uma correspondência exata de texto no código da aba
atual enquanto você digita; pressione <code>Enter</code> para ir à próxima correspondência.</p>

<hr>

<h2>Cola rápida</h2>
<table>
<tr><th>Eu quero...</th><th>Eu escrevo</th></tr>
<tr><td>Segurar / pressionar N vezes</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>Esperar</td><td><code>wait 1s</code></td></tr>
<tr><td>Mover o cursor</td><td><code>move "X,Y"</code></td></tr>
<tr><td>Clicar num ponto</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>Nomear e chamar uma ação</td><td><code>row nome = ...</code> / <code>paff("nome")</code></td></tr>
<tr><td>Repetir uma ação nomeada</td><td><code>paff("nome"*10)</code></td></tr>
<tr><td>Fazer várias coisas juntas</td><td><code>together { ... }</code></td></tr>
<tr><td>Digitar texto rapidamente</td><td><code>text(H, e, l, l, o)</code></td></tr>
<tr><td>Um script em várias pressões</td><td><code>ram1 { ... }</code>, <code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODY_ZH = """
<h2>基本命令</h2>
<table>
<tr><th>命令</th><th>作用</th></tr>
<tr><td><code>hold W 20s</code></td><td>按住 W 键 20 秒</td></tr>
<tr><td><code>tap SPACE 20</code></td><td>连续按空格键 20 次</td></tr>
<tr><td><code>wait 1.5s</code></td><td>等待 1.5 秒</td></tr>
<tr><td><code>move "1200,650"</code></td><td>将光标瞬间移动到指定位置</td></tr>
</table>
<p>数字后面的字母 <code>s</code> 是可选的 —— <code>hold W 20</code> 和
<code>hold W 20s</code> 效果完全相同，但带 <code>s</code> 读起来更自然。</p>

<h2>按键与坐标</h2>
<table>
<tr><td><code>tap LMB 20 at "1200,650"</code></td><td>移动到该位置并点击 20 次</td></tr>
<tr><td><code>hold RMB 0.5s at "800,400"</code></td><td>移动过去并按住右键 0.5 秒</td></tr>
<tr><td><code>hold E 2s at "800,400"</code></td><td>适用于任意按键，不仅限于鼠标</td></tr>
</table>
<p>任意命令都可以使用字母、数字、F1–F24、方向键、命名按键
（<code>SPACE</code>、<code>ENTER</code>、<code>CTRL</code>……）以及符号键
（<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code>）—— 规则处处相同。</p>
<div class="tip">无需猜测坐标：将光标悬停在目标位置并按下 <b>F8</b>
（可在设置中更改）—— 坐标会自动复制到剪贴板。</div>

<h3>自动点击 — tap KEY auto Ns</h3>
<pre>tap RMB auto 10s
tap LMB auto 5s at "800,400"</pre>
<p>不再是固定次数的点击，而是在指定时间内快速连续点击。仅适用于
<code>LMB</code> 和 <code>RMB</code>（鼠标）；键盘按键请使用普通的 <code>tap KEY N</code>。</p>

<h3>完整按键与按钮列表</h3>
<table>
<tr><th>分组</th><th>名称</th></tr>
<tr><td>鼠标</td><td><code>LMB</code>、<code>RMB</code>、<code>MMB</code>（中键）</td></tr>
<tr><td>方向键</td><td><code>UP</code>、<code>DOWN</code>、<code>LEFT</code>、<code>RIGHT</code></td></tr>
<tr><td>修饰键</td><td><code>SHIFT</code>、<code>CTRL</code>、<code>ALT</code>、<code>WIN</code>（以及区分左右的 <code>LSHIFT</code>/<code>RSHIFT</code>、<code>LCTRL</code>/<code>RCTRL</code>、<code>LALT</code>/<code>RALT</code>）</td></tr>
<tr><td>功能按键</td><td><code>TAB</code>、<code>ESC</code>、<code>ENTER</code>、<code>SPACE</code>、<code>BACKSPACE</code>、<code>DELETE</code>、<code>INSERT</code>、<code>HOME</code>、<code>END</code>、<code>PAGEUP</code>、<code>PAGEDOWN</code>、<code>CAPSLOCK</code>、<code>NUMLOCK</code>、<code>SCROLLLOCK</code>、<code>PRINTSCREEN</code>、<code>PAUSE</code>、<code>MENU</code></td></tr>
<tr><td>功能键</td><td><code>F1</code> – <code>F24</code></td></tr>
<tr><td>数字键盘</td><td><code>NUM0</code> – <code>NUM9</code></td></tr>
<tr><td>媒体键</td><td><code>MEDIAPLAY</code>、<code>MEDIANEXT</code>、<code>MEDIAPREV</code>、<code>MEDIASTOP</code>、<code>VOLUMEUP</code>、<code>VOLUMEDOWN</code>、<code>VOLUMEMUTE</code></td></tr>
<tr><td>字母、数字、符号</td><td><code>A</code>–<code>Z</code>、<code>0</code>–<code>9</code>、<code>/</code> <code>.</code> <code>-</code> <code>'</code> <code>`</code> <code>[</code> <code>]</code> <code>\\</code></td></tr>
</table>

<h2>together —— 多个动作同时进行</h2>
<pre>together { hold W 1s; hold D 1s }</pre>
<p>里面的所有命令在同一时刻开始。具体规则如下：</p>
<table>
<tr><td>重复按键</td><td>不允许 —— 即使按键被藏在变量（<code>row</code>/<code>paff</code>）里也会被检测到</td></tr>
<tr><td><code>tap</code> + <code>hold</code></td><td><code>tap</code> 会在该代码块中最长的 <code>hold</code> 时间内居中对齐</td></tr>
<tr><td><code>wait</code> / <code>move</code></td><td>立即开始，与其他动作同步</td></tr>
<tr><td>带 <code>at</code> 的命令</td><td>先移动光标，再执行动作</td></tr>
</table>
<p>例如，在 <code>together { hold W 2s; tap LMB 5 }</code> 中，五次点击恰好发生在
两秒 <code>hold</code> 的正中间，而不是开头。</p>

<h2>变量 —— row 和 paff</h2>
<pre>row intro = hold W 20s
paff("intro")
paff("intro"*10)          # 重复 10 次
paff(("intro"*10)*10)     # 重复 100 次
paff(hold A 20s)          # 直接使用命令，无需 row</pre>
<p><code>row</code> 只是给一个动作命名 —— 它本身并不会被执行。
变量不能包含另一个变量 —— 那样会报错。</p>

<h2>text —— 快速输入字符</h2>
<pre>text(H, e, l, l, o)
text(H, e, l, l, o, SPACE, W, o, r, l, d)</pre>
<p>按顺序依次按下列出的字符，每个一次。在
<code>text(...)</code> 内可以使用任意按键 —— 字母、命名按键（<code>SPACE</code>、
<code>ENTER</code>）以及符号键。</p>

<h2>ram —— 分多次按键运行的脚本</h2>
<pre>ram1 { hold W 1s }
ram2 { hold S 1s }
ram3 { tap SPACE 5 }</pre>
<p>每次按下运行快捷键都会按顺序执行一个代码块：第一次按下运行
<code>ram1</code>，第二次运行 <code>ram2</code>，依此类推 —— 代码块数量没有限制。
停止快捷键（默认 <code>F7</code>）会重置计数器 —— 下次运行将重新从
<code>ram1</code> 开始。</p>

<h2>注释与空行</h2>
<p><code>#</code> 会将该行后面的内容变为注释：<code>hold W 1s # 按住 W</code>。
空行会被直接跳过，没有任何延迟。</p>

<h2>自动暂停</h2>
<p>在任意两个连续命令之间（<code>together</code> 内部除外 ——
那里所有动作仍然是同时进行的），程序会自动保留 0.01 秒的暂停 —— 用于防止
键盘/鼠标事件过于紧凑而彼此干扰。不需要额外插入
<code>wait 0.01s</code> —— 这已经被计入时间估算中了。</p>

<h2>创建和命名脚本</h2>
<p>"新建脚本"会在应用窗口内直接打开一个小的命名卡片 —— 绝不会打开
单独的弹出窗口。名称不能包含空格；如果包含空格，输入框会高亮显示并
提示错误。去掉空格（用下划线代替效果不错）后重试即可。</p>

<h2>三个点按钮 —— 更多操作</h2>
<p>"运行"/"停止"旁边的三个点按钮可打开：<b>保存</b>、
<b>另存为……</b>、<b>关闭标签页</b>以及<b>启用/禁用附加绑定</b> ——
最后一项会临时禁用在设置中为单个脚本分配的快捷键
（全局的运行/停止/捕获快捷键仍然有效）。</p>

<h2>设置</h2>
<table>
<tr><td>语言</td><td>8 种界面语言，立即生效</td></tr>
<tr><td>界面大小</td><td>80–150%——缩放整个界面，包括编辑器</td></tr>
<tr><td>脚本文件夹</td><td>“打开文件夹”按钮——打开存放脚本的文件夹</td></tr>
<tr><td>快捷键</td><td>运行（<code>F6</code>）、停止（<code>F7</code>）、捕获坐标（<code>F8</code>）、开关附加快捷键</td></tr>
<tr><td>重置设置</td><td>恢复全部默认值。不会动已保存的脚本</td></tr>
</table>

<h2>单个脚本的设置</h2>
<p>“+”右侧的齿轮按钮——仅作用于当前标签页中的脚本。</p>
<table>
<tr><td>快捷键</td><td>该脚本专属的按键。即使脚本未打开也能触发</td></tr>
<tr><td>禁用输入</td><td>运行期间锁定键盘和鼠标。停止键始终有效</td></tr>
<tr><td>执行速度</td><td>程序在每条命令后自动插入的停顿</td></tr>
<tr><td>鼠标移动速度</td><td>0——光标平滑移动到目标点，30——瞬间到达</td></tr>
<tr><td>动作速度</td><td><code>tap</code> 中重复按下之间的停顿</td></tr>
</table>

<h2>标签页与搜索</h2>
<p>可以同时打开多个脚本，每个都在自己的标签页中（标签旁的"+"
按钮用于新建标签，标签上的小×用于关闭）。顶部的
搜索框会在你输入时查找当前标签代码中的精确文本匹配；
按 <code>Enter</code> 跳转到下一个匹配项。</p>

<hr>

<h2>速查表</h2>
<table>
<tr><th>我想要……</th><th>我这样写</th></tr>
<tr><td>按住 / 按 N 次</td><td><code>hold W 1s</code> / <code>tap W 5</code></td></tr>
<tr><td>等待</td><td><code>wait 1s</code></td></tr>
<tr><td>移动光标</td><td><code>move "X,Y"</code></td></tr>
<tr><td>在某点点击</td><td><code>tap LMB 1 at "X,Y"</code></td></tr>
<tr><td>命名并调用一个动作</td><td><code>row 名称 = ...</code> / <code>paff("名称")</code></td></tr>
<tr><td>重复一个命名动作</td><td><code>paff("名称"*10)</code></td></tr>
<tr><td>同时做多件事</td><td><code>together { ... }</code></td></tr>
<tr><td>快速输入文字</td><td><code>text(H, e, l, l, o)</code></td></tr>
<tr><td>分多次按键运行的脚本</td><td><code>ram1 { ... }</code>、<code>ram2 { ... }</code></td></tr>
</table>
"""

HELP_BODIES = {
    "ru": HELP_BODY_RU,
    "en": HELP_BODY_EN,
    "uk": HELP_BODY_UK,
    "es": HELP_BODY_ES,
    "fr": HELP_BODY_FR,
    "de": HELP_BODY_DE,
    "pt": HELP_BODY_PT,
    "zh": HELP_BODY_ZH,
}


class HelpPage(QWidget):
    """One continuously scrollable help document, embedded in the main
    window's page stack (never a popup window)."""

    def __init__(self, lang="ru", parent=None):
        super().__init__(parent)
        self.lang = lang

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(10)

        header = QVBoxLayout()
        header.setSpacing(2)
        self.title = QLabel(tr("help", lang))
        self.title.setObjectName("pageTitle")
        header.addWidget(self.title)
        self.subtitle = QLabel(tr("help_subtitle", lang))
        self.subtitle.setObjectName("pageSubtitle")
        header.addWidget(self.subtitle)
        root.addLayout(header)

        self.browser = QTextBrowser()
        self.browser.setObjectName("helpBrowser")
        self.browser.setOpenExternalLinks(True)
        root.addWidget(self.browser, 1)

        self._render_body()

    def _render_body(self):
        # QTextBrowser renders an isolated document that does not inherit
        # the (scaled) application stylesheet, so the help CSS has to be
        # scaled by hand or the page stays 13px while the rest of the app
        # grows around it.
        body = HELP_BODIES.get(self.lang, HELP_BODY_EN)
        self.browser.setHtml(_table_style(scaling.scale_factor()) + body)

    def refresh_scale(self):
        """Re-render at the current interface scale (see _render_body)."""
        self._render_body()

    def retranslate(self, lang):
        self.lang = lang
        self.title.setText(tr("help", lang))
        self.subtitle.setText(tr("help_subtitle", lang))
        self._render_body()
