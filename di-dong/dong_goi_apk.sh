#!/bin/zsh
# Đóng gói PDF-HT cho Android.  ./dong_goi_apk.sh        → bản phát cho người dùng
#                               ./dong_goi_apk.sh thu    → bản thử (cho phép soi lỗi), không phát
set -e
cd "${0:A:h}"
A=~/.pdfht/android; export JAVA_HOME=$A/jdk/Contents/Home; BT=$A/sdk/build-tools/36.0.0; JAR=$A/sdk/platforms/android-36/android.jar; export PATH=$JAVA_HOME/bin:$PATH
VER=$(<PHIENBAN); MA=$(echo $VER | awk -F. '{print $1*10000+$2*100+$3}')
O=$A/build; rm -rf $O; mkdir -p $O/lop $O/dex $O/ts "../Bộ cài"; cp -R web $O/ts/web; [[ -f ../assets/ung-ho.png ]] && cp ../assets/ung-ho.png $O/ts/web/ung-ho.png; find $O/ts -name .DS_Store -delete
sed -i '' "s/PDF-HT cho Android [0-9.]*/PDF-HT cho Android $VER/" $O/ts/web/app.js
[[ $1 == thu ]] && C=(--debug-mode) || C=()
$BT/aapt2 compile --dir android/res -o $O/res.zip
$BT/aapt2 link -o $O/a.apk -I $JAR --manifest android/AndroidManifest.xml -A $O/ts --min-sdk-version 26 --target-sdk-version 36 --version-code $MA --version-name $VER $C $O/res.zip
javac -nowarn -Xlint:-options -source 11 -target 11 -encoding UTF-8 -classpath $JAR -d $O/lop android/java/com/pdfht/mobile/*.java 2>&1 | grep -v "^Note:" || true
$BT/d8 --release --min-api 26 --lib $JAR --output $O/dex $O/lop/com/pdfht/mobile/*.class
(cd $O/dex && zip -q ../a.apk classes.dex)
$BT/zipalign -P 16 -f 4 $O/a.apk $O/b.apk
K=$A/khoa; if [[ ! -f $K/pdfht.p12 ]]; then            # khoá kí: tạo một lần, mất là không cập nhật đè được bản đã phát
  mkdir -p $K; chmod 700 $K; (umask 077; openssl rand -hex 24 > $K/mat-khau.txt)
  keytool -genkeypair -keystore $K/pdfht.p12 -storetype PKCS12 -storepass:file $K/mat-khau.txt -alias pdfht -keyalg RSA -keysize 3072 -validity 14600 -dname "CN=PDF-HT" 2>/dev/null; chmod 600 $K/*
fi
[[ $1 == thu ]] && RA=$A/PDF-HT-thu.apk || RA="../Bộ cài/PDF-HT-Android-$VER.apk"
$BT/apksigner sign --ks $K/pdfht.p12 --ks-pass file:$K/mat-khau.txt --ks-key-alias pdfht --out "$RA" $O/b.apk; rm -f "$RA.idsig"
$BT/apksigner verify --min-sdk-version 26 "$RA"; ls -la "$RA"
