# Сборка Матрёшки 18.7.2 из исходников

Документ описывает, как из архива исходников \`matryoshka-os-18.7.2-source.tar.gz\` заново собрать всё, что лежит в выпуске [v18.7.2](https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/tag/v18.7.2):

- установочный образ \`matryoshka-os-18.7.2-amd64.iso\` и его части \`.part00\`, \`.part01\` вместе с \`SHA256SUMS\` и \`join.sh\`;
- пакет обновления \`matryoshka-update-18.7.2.tar.gz\`;
- программу \`MatryoshkaBoot.exe\` для загрузки Матрёшки из Windows.

Весь собственный код Матрёшки написан ИИ.

## Подготовка

Распакуйте архив и перейдите в его каталог:

\`\`\`sh
tar xzf matryoshka-os-18.7.2-source.tar.gz
cd matryoshka-os-18.7.2-source
\`\`\`

Все команды ниже выполняются из этого каталога, если не сказано иначе.

Сборка шла на Debian 13 (amd64). Нужны права \`sudo\` без пароля или работа от root: шаги распаковки и изменения файловой системы образа выполняются через \`sudo\`.

Пакеты Debian 13:

\`\`\`sh
sudo apt-get install -y xorriso squashfs-tools rsync dpkg-dev apt-utils coreutils curl git python3 gcc mingw-w64 grub-pc-bin grub-common
\`\`\`

\`apt-utils\` нужен для \`apt-ftparchive\`, \`mingw-w64\`, \`grub-pc-bin\` и \`grub-common\` — только для \`MatryoshkaBoot.exe\`. Для проверки образа в виртуальной машине пригодятся \`qemu-system-x86\` и \`ovmf\`.

Место на диске: для пересборки образа нужно около 25 ГБ свободного места (образ 18.7.1 около 3,9 ГБ, распакованная файловая система около 11 ГБ, новый squashfs около 3,7 ГБ, новый образ около 3,9 ГБ). Пакет обновления и программа для Windows занимают мало места.

## 1. Образ 18.7.2

### Как он был сделан

Образ 18.7.2 — это образ 18.7.1, в который поставлен Матрёшка Офис 1.3.2 и добавлены файлы 18.7.2. Полная сборка через live-build не запускалась. Для такой переделки в репозитории есть \`packaging/remaster/remaster-iso.sh\` с тремя шагами: \`unpack\`, \`apply\`, \`pack\`.

Честно о том, как шла работа: шаги \`unpack\` и \`apply\` при сборке 18.7.2 выполнялись вручную теми же командами, что записаны в скрипте, а через сам скрипт запускался шаг \`pack\`. Ниже все три шага даны через скрипт: он делает то же самое.

### 1.1. Образ 18.7.1

Скачайте части образа 18.7.1 из выпуска [v18.7.1](https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/tag/v18.7.1) и склейте их:

\`\`\`sh
mkdir -p ../dl1871 && cd ../dl1871
curl -LO https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/download/v18.7.1/matryoshka-os-18.7.1-amd64.iso.part00
curl -LO https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/download/v18.7.1/matryoshka-os-18.7.1-amd64.iso.part01
curl -LO https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/download/v18.7.1/SHA256SUMS
cat matryoshka-os-18.7.1-amd64.iso.part00 matryoshka-os-18.7.1-amd64.iso.part01 > matryoshka-os-18.7.1-amd64.iso
sha256sum -c SHA256SUMS
cd ../matryoshka-os-18.7.2-source
\`\`\`

Проверка должна выдать «OK» для обеих частей и образа.

### 1.2. Пакет Матрёшка Офис 1.3.2

Пакет берётся из выпуска [office-1.3.2](https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/tag/office-1.3.2):

\`\`\`sh
mkdir -p ../extra
curl -L -o ../extra/matryoshka-office_1.3.2_all.deb https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/download/office-1.3.2/matryoshka-office_1.3.2_all.deb
echo "4767b2803f8cc739b2feeeeb65e0a9f17e0814eeb82a9c6f990c3af347dbf149  ../extra/matryoshka-office_1.3.2_all.deb" | sha256sum -c
\`\`\`

### 1.3. Файлы, которые кладутся в образ

В образ копируется не весь каталог \`config/includes.chroot_after_packages/\`, а только файлы, изменённые в 18.7.1 и 18.7.2. Проще всего взять их из пакета обновления 18.7.1 и добавить файлы 18.7.2:

\`\`\`sh
mkdir -p ../inc
curl -L -o ../inc/u1871.tar.gz https://github.com/ivanivorontsov-sudo/matryoshka-os/releases/download/v18.7.1/matryoshka-update-18.7.1.tar.gz
tar xzf ../inc/u1871.tar.gz -C ../inc includes
I=config/includes.chroot_after_packages
for f in \
  etc/xdg/autostart/matryoshka-install-mode.desktop \
  etc/xdg/kde-mimeapps.list \
  usr/lib/matryoshka/install-mode.sh \
  usr/local/bin/matryoshka-office \
  usr/local/bin/matryoshka-pismo \
  usr/local/bin/matryoshka-prezentacii \
  usr/local/bin/matryoshka-tablitsy \
  usr/share/applications/matryoshka-office-zapas.desktop
do
  mkdir -p ../inc/includes/$(dirname $f)
  cp -a $I/$f ../inc/includes/$f
done
find ../inc/includes -type f -o -type l | sort
\`\`\`

Должно получиться 11 файлов:

- из обновления 18.7.1 (ночной свет): \`etc/xdg/autostart/matryoshka-night.desktop\`, \`usr/local/bin/matryoshka-night\`, \`usr/share/applications/matryoshka-night.desktop\`;
- из 18.7.2: восемь файлов из списка выше. \`usr/local/bin/matryoshka-pismo\`, \`matryoshka-prezentacii\` и \`matryoshka-tablitsy\` — символьные ссылки на \`matryoshka-office\`.

Файл \`usr/share/applications/matryoshka-office.desktop\` в 18.7.2 удалён из репозитория, но копирование (\`rsync\`) ничего не удаляет, поэтому в образе 18.7.2 он остался от 18.7.1. Это так и в выпущенном образе.

### 1.4. Пересборка

\`\`\`sh
export W=/var/tmp/matryoshka-remaster
sh packaging/remaster/remaster-iso.sh unpack ../dl1871/matryoshka-os-18.7.1-amd64.iso
sh packaging/remaster/remaster-iso.sh apply ../inc/includes ../extra/matryoshka-office_1.3.2_all.deb
sh packaging/remaster/remaster-iso.sh pack ../dl1871/matryoshka-os-18.7.1-amd64.iso ../matryoshka-os-18.7.2-amd64.iso 18.7.2
\`\`\`

Что делают шаги:

- \`unpack\` достаёт из образа \`/live/filesystem.squashfs\`, \`/sha256sum.txt\` и \`/.disk/info\` и распаковывает squashfs в \`$W/root\`;
- \`apply\` ставит в \`$W/root\` через \`chroot\` и \`dpkg -i\` указанные пакеты, затем копирует туда каталог с файлами (\`rsync -rlK\`);
- \`pack\` записывает версию в \`/etc/matryoshka-version\`, собирает новый squashfs (\`mksquashfs -comp xz -b 131072\`), обновляет \`/.disk/info\` и суммы в \`/sha256sum.txt\` и собирает новый образ через \`xorriso\` с \`-boot_image any replay\`, поэтому загрузочные записи BIOS и UEFI остаются как в 18.7.1. Ядро, загрузчик, меню и заставка GRUB не меняются.

Если \`$W/new.squashfs\` уже есть, \`pack\` использует его и не собирает squashfs заново.

Рабочий каталог можно удалить после сборки: \`sudo rm -rf /var/tmp/matryoshka-remaster\`.

### 1.5. Части и SHA256SUMS

Образ режется на части по 1900 МиБ:

\`\`\`sh
cd ..
split -b 1900M -d -a 2 matryoshka-os-18.7.2-amd64.iso matryoshka-os-18.7.2-amd64.iso.part
sha256sum matryoshka-os-18.7.2-amd64.iso matryoshka-os-18.7.2-amd64.iso.part00 matryoshka-os-18.7.2-amd64.iso.part01 > SHA256SUMS
printf '#!/bin/sh\nset -e\ncat matryoshka-os-18.7.2-amd64.iso.part00 matryoshka-os-18.7.2-amd64.iso.part01 > matryoshka-os-18.7.2-amd64.iso\nsha256sum -c SHA256SUMS\n' > join.sh
cat SHA256SUMS
\`\`\`

Суммы выпущенного образа:

\`\`\`
57bc92e1850e17b77d75a5f82377a5cce49c7ae9da07df57eae309c0b2439a21  matryoshka-os-18.7.2-amd64.iso
2996029b26fd989c001af3233784808771081059f79a7bce215f3d7b7b5db6a0  matryoshka-os-18.7.2-amd64.iso.part00
9612588b46c59c886aa3cb090576d1548547bf250013c1a8b9a91c36387cffc7  matryoshka-os-18.7.2-amd64.iso.part01
\`\`\`

Нарезка выпущенного образа этой командой даёт части с теми же суммами. Совпадёт ли сумма самого образа при повторной пересборке, не проверялось: squashfs и ISO записывают время сборки, поэтому суммы могут отличаться. Содержимое можно сравнить по списку пакетов \`/live/filesystem.packages\` и файлам внутри образа.

### Полная сборка через live-build

В репозитории есть \`build.sh\` и конфигурация \`config/\` для сборки образа с нуля через \`live-build\` (см. \`README.md\` и \`docs/DEVELOPER.md\`). Скрипт скачивает внешние компоненты из интернета (базы антивируса, списки блокировки, ИванКод, модель голосового ввода и другие). Образ 18.7.2 так не собирался, и совпадение результата с выпущенным образом не проверялось.

## 2. Пакет обновления 18.7.2

Пакет собирает \`packaging/matryoshka-upgrade/make-bundle.sh\`. Ему нужны тот же каталог файлов \`../inc/includes\` (раздел 1.3) и тот же пакет офиса \`../extra\`:

\`\`\`sh
INC=$PWD/../inc/includes EXTRA=$PWD/../extra sh packaging/matryoshka-upgrade/make-bundle.sh 18.7.2 $PWD/../out
cat ../out/matryoshka-update-18.7.2.tar.gz.sha256
\`\`\`

Без \`INC\` скрипт положил бы в архив весь \`config/includes.chroot_after_packages/\`, а выпущенный архив содержит только эти 11 файлов. \`EXTRA\` кладёт пакет офиса в \`matryoshka-repo/\` внутри архива и добавляет \`matryoshka-office\` в список пакетов.

Проверка при подготовке этого документа: архив, собранный так из архива исходников коммита 03d539e, по содержимому совпал с выпущенным \`matryoshka-update-18.7.2.tar.gz\`. Сумма самого файла \`.tar.gz\` другая (\`be0bbe99e9b594f74dfc53105ae85205605667ce25a3baf3cacd0a162078bcb1\` у выпущенного), потому что gzip записывает время упаковки.

## 3. MatryoshkaBoot.exe

Программа написана на C (Win32) и собирается кросс-компилятором mingw-w64 на Debian 13. Wine и PyInstaller не используются; Wine применялся только для проверки окна.

\`\`\`sh
sh tools/windows-boot/build.sh
cat tools/windows-boot/out/MatryoshkaBoot.exe.sha256
\`\`\`

Что делает \`build.sh\`:

- \`grub-mkimage -O i386-pc\` собирает \`core.img\` GRUB с начальным конфигом \`tools/windows-boot/grub/early.cfg\`, затем \`lnxboot.img\` и \`core.img\` склеиваются в \`g2ldr\`;
- \`g2ldr.mbr\` копируется из \`grub-pc-bin\`;
- \`g2ldr\` и \`g2ldr.mbr\` встраиваются в программу как ресурсы (\`windres\`, \`src/app.rc\`);
- \`x86_64-w64-mingw32-gcc\` собирает \`src/main.c\` и \`src/core.c\` в \`out/MatryoshkaBoot.exe\` и пишет \`out/MatryoshkaBoot.exe.sha256\`.

Файлы GRUB берутся из пакетов Debian \`grub-pc-bin\` и \`grub-common\` версии 2.12-9+deb13u4, той же, что в образе (в образе \`grub-common\` 2.12-9+deb13u4). GRUB распространяется по GPL-3.0-or-later.

Версии на сборочной машине: gcc-mingw-w64-x86-64 14.2.0, mingw-w64 12.0.0.

Выпущенный \`MatryoshkaBoot.exe\`: 346624 байта, sha256 \`6b1e3cbf47c7a5cebca639348e94b3e181356e376aaf491afebf9ac0e2bc264e\`. Повторная сборка даёт файл того же размера, но с другой суммой: отличаются 4 байта, это отметка времени в заголовке exe и в ресурсах.

Подробнее о работе программы: \`tools/windows-boot/README.md\`.

## 4. Проверки

\`\`\`sh
python3 -m unittest tests/test_office_fallback.py
python3 -m unittest tests/test_night.py
sh tools/windows-boot/tests/run.sh ../matryoshka-os-18.7.2-amd64.iso
\`\`\`

- \`tests/test_office_fallback.py\` — 7 проверок запасного запуска LibreOffice, если Матрёшка Офис не открылся;
- \`tests/test_night.py\` — ночной свет;
- \`tools/windows-boot/tests/run.sh\` собирает тесты ядра программы для Windows обычным \`cc\` и проверяет SHA-256, разбор \`SHA256SUMS\` и имён частей, сборку частей, чтение файлов из ISO, составление меню GRUB и разбор вывода \`bcdedit\`. Последней строкой печатается число проверок и число неудачных.

Загрузка образа и работа программы на Windows проверяются отдельно, в виртуальной машине или на компьютере.
