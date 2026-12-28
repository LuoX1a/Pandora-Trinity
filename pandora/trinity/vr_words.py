"""Approved Observatory copy. Language comes from Trinity's selected locale."""
TABLE = """INTRO|Vamos a calibrar tu seguimiento ocular.|Let's calibrate your eye tracking.|アイトラッキングのキャリブレーションを開始します。
AUDIO_INTRO|Cuando te pidamos cerrar los ojos, espera a escuchar un sonido antes de abrirlos.|When asked to close your eyes, wait until you hear a sound before opening them.|目を閉じるよう指示されたら、音が鳴るまで目を開けずにお待ちください。
AUDIO_OK|Este sonido indica que puedes abrir los ojos.|This sound means you can open your eyes.|この音が鳴ったら、目を開けてください。
AUDIO_RETRY|Si escuchas este sonido, abre los ojos para volver a intentarlo.|If you hear this sound, open your eyes to try again.|この音が鳴ったら、目を開けてもう一度試してください。
RELAX|Relaja los ojos y mira al centro.|Relax your eyes and look straight ahead.|目の力を抜いて、正面を見てください。
CLOSE_SLOW|Cierra lentamente ambos ojos y espera hasta escuchar un sonido.|Slowly close both eyes and wait until you hear a sound.|両目をゆっくり閉じ、音が鳴るまでお待ちください。
REOPEN|Abre lentamente los ojos.|Slowly open your eyes.|ゆっくり目を開けてください。
SQUINT|Entrecierra ligeramente los ojos.|Squint slightly.|目を軽く細めてください。
BLINK|Parpadea con naturalidad varias veces.|Blink naturally a few times.|自然に何度かまばたきをしてください。
LEFT|Cierra únicamente el ojo izquierdo hasta escuchar un sonido.|Close only your left eye until you hear a sound.|音が鳴るまで左目だけを閉じてください。
RIGHT|Cierra únicamente el ojo derecho hasta escuchar un sonido.|Close only your right eye until you hear a sound.|音が鳴るまで右目だけを閉じてください。
OPEN_ONE|Ahora vuelve a abrirlo.|Now open it again.|もう一度、目を開けてください。
WIDEN|Abre los ojos tanto como te resulte cómodo.|Open your eyes as wide as is comfortable.|無理のない範囲で、目を大きく開いてください。
HEAD|Mantén la cabeza relajada y estable.|Keep your head relaxed and steady.|力を抜いて、頭を安定させてください。
FIX_POINT|Mira el punto. Mantén la cabeza al centro.|Look at the dot. Keep your head centered.|点を見て、頭を正面に向けたままお待ちください。
ALIGN|Mira al frente. Cuando aparezca el punto, usa el gatillo si necesitas centrarlo.|Look ahead. When the dot appears, press the trigger if you need to center it.|正面を向き、点が現れたら必要に応じてトリガーで中央に合わせてください。
WAIT_DOT|Con el punto blanco, espera con los ojos abiertos. En verde, actúa.|Keep your eyes open and wait while the dot is white. Act when it turns green.|点が白い間は目を開けて待ち、緑に変わったら動作を始めてください。
TURN_UP|Mira el punto e inclina la cabeza despacio hacia arriba.|Watch the dot and slowly tilt your head up.|点を見たまま、ゆっくり頭を上に向けてください。
TURN_DOWN|Mira el punto e inclina la cabeza despacio hacia abajo.|Watch the dot and slowly tilt your head down.|点を見たまま、ゆっくり頭を下に向けてください。
TURN_LEFT|Mira el punto y gira la cabeza despacio a la izquierda.|Watch the dot and slowly turn your head left.|点を見たまま、ゆっくり頭を左に向けてください。
TURN_RIGHT|Mira el punto y gira la cabeza despacio a la derecha.|Watch the dot and slowly turn your head right.|点を見たまま、ゆっくり頭を右に向けてください。
RETURN_CENTER|Vuelve al centro sin apartar la mirada.|Return to center while looking at the dot.|点を見たまま、頭を正面に戻してください。
TURN_OTHER|Mira el punto y mueve la cabeza en sentido contrario al giro anterior.|Watch the dot and turn your head the other way this time.|点を見たまま、今度は先ほどと反対の方向に頭を動かしてください。
GAZE|Sigue el orbe únicamente con la mirada.|Follow the orb using only your eyes.|視線だけでオーブを追ってください。
SUCCESS|✓|✓|✓
RETRY|Vamos a intentarlo una vez más.|Let's try that once more.|もう一度試してみましょう。
COMPLETE|Calibración completada.|Calibration complete.|キャリブレーションが完了しました。
FREE_GAZE|Ahora puedes mover el orbe con tu mirada.|You can now move the orb with your gaze.|視線でオーブを動かせるようになりました。
CANCEL|Mantén A o X para cancelar.|Hold A or X to cancel.|A または X ボタンを長押ししてキャンセルできます。
CANCEL_TRIGGER|Mantén el gatillo para cancelar.|Hold the trigger to cancel.|トリガーを長押ししてキャンセルできます。
EXIT|Mantén el gatillo para terminar.|Hold the trigger to finish.|トリガーを長押しして終了してください。
WAIT_CAMERA|Esperando las cámaras oculares.|Waiting for the eye cameras.|目のカメラからの映像を待っています。
LOST_TRACKING|No podemos detectar tus ojos. Ajusta ligeramente las cámaras.|We can't detect your eyes. Adjust the cameras slightly.|目を検出できません。カメラの位置を少し調整してください。
WAIT_STABLE|Mantén la cabeza estable un momento.|Hold your head steady for a moment.|少しの間、頭を安定させてください。
WAIT_CONTROLLER|Activa al menos un controlador.|Activate at least one controller.|コントローラーを少なくとも1台オンにしてください。
XR_FOCUS|Regresa al Observatorio para continuar.|Return to the Observatory to continue.|続行するにはオブザーバトリーに戻ってください。
WAIT_LINK|Se ha interrumpido la conexión con Trinity.|The connection to Trinity has been interrupted.|Trinity との接続が中断されました。
FAILED|No se pudo completar la calibración.|Calibration could not be completed.|キャリブレーションを完了できませんでした。
SAVE_FAILED|No se pudo guardar el perfil.|The profile could not be saved.|プロファイルを保存できませんでした。"""

COPY = {key: dict(zip(("es","en","ja"),values)) for key,*values in
        (row.split("|") for row in TABLE.splitlines())}

EXTRA = """INTRO|现在开始校准眼动追踪。|Wir kalibrieren deine Blickerfassung.
AUDIO_INTRO|当提示闭眼时，请等听到声音后再睁眼。|Öffne nach dem Schließen die Augen erst beim Signalton.
AUDIO_OK|听到这个声音后请睁眼。|Bei diesem Ton kannst du die Augen öffnen.
AUDIO_RETRY|听到这个声音后请睁眼重试。|Öffne bei diesem Ton die Augen für einen neuen Versuch.
RELAX|放松双眼，直视前方。|Entspanne die Augen und schau geradeaus.
CLOSE_SLOW|慢慢闭上双眼，等听到声音。|Schließe langsam beide Augen und warte auf den Ton.
REOPEN|慢慢睁开双眼。|Öffne langsam die Augen.
SQUINT|轻轻眯起双眼。|Kneife die Augen leicht zusammen.
BLINK|自然地眨几次眼。|Blinzle ein paarmal ganz natürlich.
LEFT|只闭上左眼，直到听到声音。|Schließe nur das linke Auge bis zum Ton.
RIGHT|只闭上右眼，直到听到声音。|Schließe nur das rechte Auge bis zum Ton.
OPEN_ONE|现在重新睁开这只眼。|Öffne das Auge wieder.
WIDEN|在舒适的范围内尽量睁大双眼。|Öffne die Augen so weit wie angenehm.
HEAD|放松头部并保持稳定。|Halte den Kopf entspannt und ruhig.
FIX_POINT|看着光点，头部保持居中。|Schau zum Punkt und halte den Kopf mittig.
ALIGN|看向正前方。光点出现后，可按扳机键重新居中。|Schau geradeaus. Zentriere den Punkt bei Bedarf mit dem Trigger.
WAIT_DOT|白点时睁眼等待，绿点时开始动作。|Bei Weiß Augen offen halten. Bei Grün beginnen.
TURN_UP|看着光点，慢慢抬头。|Schau zum Punkt und neige den Kopf langsam nach oben.
TURN_DOWN|看着光点，慢慢低头。|Schau zum Punkt und neige den Kopf langsam nach unten.
TURN_LEFT|看着光点，慢慢向左转头。|Schau zum Punkt und drehe den Kopf langsam nach links.
TURN_RIGHT|看着光点，慢慢向右转头。|Schau zum Punkt und drehe den Kopf langsam nach rechts.
RETURN_CENTER|保持注视光点，将头转回中间。|Schau weiter zum Punkt und kehre zur Mitte zurück.
TURN_OTHER|看着光点，向上次相反的方向转头。|Schau zum Punkt und drehe den Kopf diesmal zur anderen Seite.
GAZE|只用眼睛跟随光球。|Folge der Kugel nur mit den Augen.
SUCCESS|✓|✓
RETRY|请再试一次。|Versuchen wir es noch einmal.
COMPLETE|校准完成。|Kalibrierung abgeschlossen.
FREE_GAZE|现在可以用视线移动光球。|Jetzt kannst du die Kugel mit dem Blick bewegen.
CANCEL|长按 A 或 X 取消。|Halte A oder X zum Abbrechen gedrückt.
CANCEL_TRIGGER|长按扳机键取消。|Halte den Trigger zum Abbrechen gedrückt.
EXIT|长按扳机键结束。|Halte den Trigger zum Beenden gedrückt.
WAIT_CAMERA|正在等待眼部摄像头。|Warte auf die Augenkameras.
LOST_TRACKING|未检测到双眼。请稍微调整摄像头。|Augen nicht erkannt. Richte die Kameras etwas nach.
WAIT_STABLE|请暂时保持头部稳定。|Halte den Kopf kurz ruhig.
WAIT_CONTROLLER|请开启至少一个手柄。|Aktiviere mindestens einen Controller.
XR_FOCUS|请返回观测站继续。|Kehre zum Observatorium zurück.
WAIT_LINK|与 Trinity 的连接已中断。|Verbindung zu Trinity unterbrochen.
FAILED|未能完成校准。|Kalibrierung nicht abgeschlossen.
SAVE_FAILED|无法保存配置。|Profil konnte nicht gespeichert werden."""
for _line in EXTRA.splitlines():
    _key,_zh,_de=_line.split("|")
    COPY[_key].update(zh=_zh,de=_de)


DIRECT = """SHORT_RELAX|Mira el punto con los ojos abiertos.|Look at the dot with your eyes open.|両目を開けて点を見てください。|睁开双眼，看着圆点。|Schau mit offenen Augen auf den Punkt.
SHORT_BLINK|Cuando aparezca el punto, parpadea dos veces.|Blink twice when the dot appears.|点が出たら2回まばたきしてください。|圆点出现时，眨眼两次。|Blinzle zweimal, wenn der Punkt erscheint.
BLINK_ONE|Parpadea una vez más.|Blink once more.|もう一度まばたきしてください。|再眨一次眼。|Blinzle noch einmal.
SHORT_GAZE|Sigue el punto solo con la mirada.|Follow the dot with just your eyes.|目だけで点を追ってください。|只用眼睛跟随圆点。|Folge dem Punkt nur mit den Augen.
OPEN_FIRST|Abre los ojos y mira el punto.|Open your eyes and look at the dot.|両目を開けて点を見てください。|睁开双眼，看着圆点。|Öffne die Augen und schau auf den Punkt.
RETRY_CLOSE|Abre los ojos. Vamos a repetir el cierre.|Open your eyes. Let's try closing them again.|両目を開けてください。もう一度試します。|请睁开双眼。我们再试一次闭眼。|Öffne die Augen. Wir versuchen es erneut.
RETRY_LEFT|Abre los ojos. Repite el guiño izquierdo.|Open both eyes. Try the left wink again.|両目を開け、左目のウインクをもう一度。|睁开双眼。请再试一次只闭左眼。|Öffne beide Augen. Zwinkere erneut links.
RETRY_RIGHT|Abre los ojos. Repite el guiño derecho.|Open both eyes. Try the right wink again.|両目を開け、右目のウインクをもう一度。|睁开双眼。请再试一次只闭右眼。|Öffne beide Augen. Zwinkere erneut rechts.
RETRY_SIDES|Repite el último guiño.|Repeat the last wink.|最後のウインクをもう一度。|请重复上一次单眼闭眼动作。|Wiederhole das letzte Zwinkern.
RETRY_FIT|Ajusta el visor y pulsa el gatillo para reintentar.|Adjust the headset and press the trigger to retry.|ヘッドセットを調整し、トリガーで再試行。|调整头显后按扳机键重试。|Richte das Headset und drücke zum Wiederholen den Trigger.
CHECK_AUDIO|Comprueba el sonido del visor y pulsa el gatillo.|Check headset audio and press the trigger.|音声を確認しトリガーを押してください。|检查头显声音并按扳机键。|Prüfe den Ton und drücke den Trigger.
RETRY_POINT|Vamos a repetir este punto.|Let's repeat this point.|この点をもう一度確認します。|我们再试一次这个点。|Wir wiederholen diesen Punkt.
FACE_FRONT|Vuelve a mirar el punto.|Look at the dot again.|もう一度点を見てください。|请再次注视圆点。|Schau wieder auf den Punkt.
DEMO_LOST|Mira al frente para recuperar el punto.|Look straight ahead to bring back the dot.|正面を見ると点が戻ります。|看向正前方以恢复圆点。|Schau geradeaus, damit der Punkt wieder erscheint.
FREE_GAZE|Mueve el punto con la mirada.|Move the dot with your eyes.|視線で点を動かしてください。|用视线移动圆点。|Bewege den Punkt mit deinem Blick.
EXIT|Mantén el gatillo para guardar y salir.|Hold the trigger to save and exit.|トリガーを長押しして保存し、終了します。|长按扳机键保存并退出。|Halte den Trigger zum Speichern und Beenden.
SAVE_FAILED|No se pudo guardar. Mantén el gatillo para reintentar.|Save failed. Hold the trigger to retry.|保存できませんでした。トリガー長押しで再試行。|保存失败。长按扳机键重试。|Speichern fehlgeschlagen. Halte den Trigger für einen neuen Versuch."""
DIRECT+="""
LIDS_BUTTON|Calibrar parpadeos|Calibrate blinks|まばたきの調整|校准眨眼|Blinzeln kalibrieren
GAZE_BUTTON|Calibrar mirada|Calibrate gaze|視線の調整|校准视线|Blick kalibrieren
LIDS_HELP|Mide la apertura y los guiños en el visor. Guarda al confirmar ambos lados.|Measure openness and winks in VR. Saves after both sides are confirmed.|VRで開き具合とウインクを測定し、両目の確認後に保存します。|在头显中测量眼睑开合和单眼眨眼，确认双眼后保存。|Öffnung und Zwinkern in VR messen. Nach Bestätigung beider Seiten wird gespeichert.
GAZE_HELP|Usa los parpadeos ya calibrados y sigue el punto en el visor.|Reuse calibrated blinks and follow the dot in VR.|保存したまばたきの設定を使い、VRで点を追います。|使用已保存的眨眼校准，在头显中跟随圆点。|Gespeicherte Lidwerte nutzen und dem Punkt in VR folgen.
LIDS_SAVED|Parpadeos calibrados.|Blinks calibrated.|まばたきの調整が完了しました。|眨眼校准完成。|Blinzeln kalibriert.
NEED_LIDS|Primero calibra los parpadeos para identificar cada ojo.|Calibrate blinks first to identify each eye.|先にまばたきの調整で左右の目を確認してください。|请先校准眨眼以识别左右眼。|Kalibriere zuerst das Blinzeln, um beide Augen zuzuordnen.
SHORT_CLOSE_SLOW|Cuando se llene el círculo, cierra los ojos despacio.~Ábrelos despacio al oír el sonido.|When the circle fills, slowly close both eyes.~Open them slowly at the sound.|円が塗りつぶされたら、両目をゆっくり閉じてください。~音が鳴ったらゆっくり開けてください。|圆圈填满时慢慢闭上双眼。~听到声音后慢慢睁开。|Schließe langsam beide Augen, sobald der Kreis gefüllt ist.~Öffne sie beim Ton langsam wieder.
SHORT_LEFT|Cuando se llene el círculo, cierra solo el ojo izquierdo.~Ábrelo al oír el sonido.|When the circle fills, close only your left eye.~Open it at the sound.|円が塗りつぶされたら、左目だけ閉じてください。~音が鳴ったら開けてください。|圆圈填满时只闭左眼。~听到声音后睁开。|Schließe nur das linke Auge, sobald der Kreis gefüllt ist.~Öffne es beim Ton.
SHORT_RIGHT|Cuando se llene el círculo, cierra solo el ojo derecho.~Ábrelo al oír el sonido.|When the circle fills, close only your right eye.~Open it at the sound.|円が塗りつぶされたら、右目だけ閉じてください。~音が鳴ったら開けてください。|圆圈填满时只闭右眼。~听到声音后睁开。|Schließe nur das rechte Auge, sobald der Kreis gefüllt ist.~Öffne es beim Ton."""
for _line in DIRECT.splitlines():
    _key,_es,_en,_ja,_zh,_de=_line.replace("~","\n").split("|")
    COPY[_key]=dict(es=_es,en=_en,ja=_ja,zh=_zh,de=_de)


def words(lang):
    code = str(lang).lower()[:2]
    if code == "jp":
        code = "ja"
    return {key: entry.get(code, entry["en"]) for key,entry in COPY.items()}

