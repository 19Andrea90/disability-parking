package it.disabilityparking.app;

import android.content.res.Configuration;
import android.os.Bundle;
import android.webkit.WebSettings;
import android.webkit.WebView;
import androidx.annotation.NonNull;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsAnimationCompat;
import androidx.core.view.WindowInsetsCompat;
import java.util.List;
import com.getcapacitor.BridgeActivity;

/**
 * Sostituisce la MainActivity vuota generata da "npx cap add android": in più registra i plugin locali (TestLab, SostAbile),
 * fissa le impostazioni della WebView che riguardano la dimensione del testo e lo zoom
 * e tiene le icone della barra di stato leggibili con il tema scuro automatico dell'app.
 *
 * Tema scuro: la pagina (CSS prefers-color-scheme) segue il tema del telefono. Il tema dell'attività (AppTheme.NoActionBar) è
 * Theme.AppCompat.DayNight: la WebView riporta quindi prefers-color-scheme in base alla modalità notte di sistema. Non si tocca
 * nulla della WebView (niente setForceDark né algorithmic darkening): con le impostazioni predefinite la pagina, che gestisce
 * già il tema scuro da sola, non viene scurita una seconda volta dal sistema.
 */
public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(TestLabPlugin.class); // prima di super.onCreate, come richiesto da Capacitor per i plugin locali
        registerPlugin(SostAbilePlugin.class);
        super.onCreate(savedInstanceState);
        try {
            // Il testo segue «Dimensione carattere» del telefono: la scala la legge SostAbilePlugin.fontScale() e l'app la applica
            // come dimensione base in rem (app.js). Il textZoom della WebView resta a 100 per non scalare due volte, in qualunque versione di Android.
            WebSettings s = getBridge().getWebView().getSettings();
            s.setTextZoom(100);
            // niente zoom a pinch della pagina (la mappa gestisce da sola il pinch): lo zoom del testo è quello di sistema
            s.setSupportZoom(false);
            s.setBuiltInZoomControls(false);
        } catch (Throwable e) {
            // se la WebView non è ancora pronta si va avanti con le impostazioni predefinite
        }
        barraDiStato();
        tastiera();
    }

    @Override
    public void onConfigurationChanged(Configuration nuova) {
        super.onConfigurationChanged(nuova); // l'attività dichiara uiMode in configChanges: il cambio di tema arriva qui, senza riavvio
        barraDiStato();
    }

    /**
     * Tastiera. Con targetSdk 35+ l'app è disegnata da bordo a bordo: Android non ridimensiona più la WebView quando si apre
     * la tastiera (adjustResize non ha effetto) e la pagina non lo sa. Qui si legge l'altezza della tastiera (inset IME, tolta la
     * barra di navigazione, che è già fuori dalla WebView grazie a adjustMarginsForEdgeToEdge) e la si passa alla pagina come
     * window.DP_KB (in px CSS) con l'evento "dp-kb": app.js la usa come --kb per tenere visibili i campi (per esempio la chat).
     * Si usa un callback di animazione, che non sostituisce il listener degli inset di Capacitor.
     */
    private int ultimoKb = -1;
    private void tastiera() {
        try {
            final WebView wv = getBridge().getWebView();
            ViewCompat.setWindowInsetsAnimationCallback(wv, new WindowInsetsAnimationCompat.Callback(WindowInsetsAnimationCompat.Callback.DISPATCH_MODE_CONTINUE_ON_SUBTREE) {
                @NonNull @Override
                public WindowInsetsCompat onProgress(@NonNull WindowInsetsCompat insets, @NonNull List<WindowInsetsAnimationCompat> anims) { manda(wv, insets); return insets; }
                @Override
                public void onEnd(@NonNull WindowInsetsAnimationCompat anim) { WindowInsetsCompat i = ViewCompat.getRootWindowInsets(wv); if (i != null) manda(wv, i); }
            });
        } catch (Throwable e) {
            // senza callback resta il calcolo della pagina (visualViewport)
        }
    }
    private void manda(WebView wv, WindowInsetsCompat insets) {
        int ime = insets.getInsets(WindowInsetsCompat.Type.ime()).bottom, nav = insets.getInsets(WindowInsetsCompat.Type.systemBars()).bottom;
        float d = getResources().getDisplayMetrics().density;
        int kb = Math.max(0, Math.round((ime - nav) / d));
        if (kb == ultimoKb) return; ultimoKb = kb;
        wv.evaluateJavascript("window.DP_KB=" + kb + ";window.dispatchEvent(new Event('dp-kb'));", null);
    }

    /** Di giorno la mappa è chiara: icone scure nella barra di stato; di notte la mappa è scura: icone chiare. */
    private void barraDiStato() {
        boolean notte = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView()).setAppearanceLightStatusBars(!notte);
    }
}
