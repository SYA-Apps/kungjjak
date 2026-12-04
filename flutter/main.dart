// 쿵짝 — Flutter WebView 래퍼
// 게임 본체는 assets/web/index.html 하나. Flutter는 껍데기 역할만 한다.
//
// 이 파일을 flutter 프로젝트의 lib/main.dart 로 덮어쓸 것.
// 자세한 절차는 flutter/README.md 참고.

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:webview_flutter/webview_flutter.dart';

import 'ad_service.dart';
import 'banner_ad_widget.dart';

// web/index.html 의 :root 변수와 같은 값을 쓴다. 한쪽만 바꾸면 색이 어긋난다.
const kBg   = Color(0xFFF2F1F8); // --bg   앱 배경색
const kInk  = Color(0xFF2E2B3A); // --ink  글자
const kMint = Color(0xFF7FD1B9); // --a    쿵

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // 폰(짧은 변 600dp 미만)만 세로로 묶는다. 폴드 펼침·태블릿은 묶지 않는다(안드로이드 16 은 어차피 무시하고,
  // 구글 권장 조치도 큰 화면의 방향 제한 삭제). 눕힌 폰은 웹의 #rotate 안내판이 맡는다.
  final v = WidgetsBinding.instance.platformDispatcher.views.first;
  final shortest = v.physicalSize.shortestSide / v.devicePixelRatio;
  if (shortest < 600) {
    SystemChrome.setPreferredOrientations([DeviceOrientation.portraitUp]);
  }
  SystemChrome.setEnabledSystemUIMode(SystemUiMode.immersiveSticky);
  AdService.init(); // 동의(UMP) → 광고 초기화. 기다리지 않는다 — 실패해도 게임은 뜬다.
  runApp(const KungjjakApp());
}

class KungjjakApp extends StatelessWidget {
  const KungjjakApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: '쿵짝',
      debugShowCheckedModeBanner: false,
      // ⚠ ThemeData() 를 그냥 두면 머티리얼 기본 '보라'가 대화상자 버튼에 나온다.
      // 게임 화면은 WebView 라 안 물들지만 Flutter 위젯(대화상자)은 물든다.
      theme: ThemeData(
        useMaterial3: true,
        scaffoldBackgroundColor: kBg,
        colorScheme: ColorScheme.fromSeed(
          seedColor: kMint,
          surface: Colors.white,
          onSurface: kInk,
        ),
      ),
      home: const GameView(),
    );
  }
}

class GameView extends StatefulWidget {
  const GameView({super.key});

  @override
  State<GameView> createState() => _GameViewState();
}

class _GameViewState extends State<GameView> with WidgetsBindingObserver {
  static const _shareCh = MethodChannel('kungjjak/share');
  late final WebViewController _web;

  // 앱을 내리거나 다른 앱으로 넘어가면 음악을 멈춘다(2026-10-08 사용자 1-1).
  // 안드로이드 웹뷰는 앱이 뒤로 가도 페이지에 visibilitychange 를 안 주는 판이 있어 직접 부른다.
  // 페이지는 음만 끊고(장치는 안 재운다), 돌아와 화면을 한 번 누르면 다시 튼다 — 9/30 실패를 되풀이하지 않게.
  // 아이폰에서는 부르지 않는다(12/5): JS 응답이 해제된 객체로 돌아오며 앱이 꺼진 충돌이 App Store 에 쌓였다
  // (webview_flutter_wkwebview · swift_abortRetainUnowned · 원인은 추정). 아이폰은 웹의 visibilitychange 에 맡긴다.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (defaultTargetPlatform == TargetPlatform.iOS) return;
    final js = state == AppLifecycleState.resumed
        ? 'window.kjResume && kjResume()'
        : 'window.kjPause && kjPause()';
    _web.runJavaScript(js).catchError((_) {});
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _web = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(kBg)
      // 웹의 「친구에게 추천하기」 단추가 보낸 글을 폰의 공유 시트로 연다(WebView 에는 navigator.share 가 없다)
      ..addJavaScriptChannel('KungShare',
          onMessageReceived: (m) => _shareCh.invokeMethod('share', m.message))
      ..loadFlutterAsset('assets/web/index.html');
  }

  /// 메뉴 화면에 있는지 확인. 뒤로가기 동작을 결정하는 데 쓴다.
  Future<bool> _isAtMenu() async {
    try {
      final r = await _web.runJavaScriptReturningResult(
        "document.getElementById('menu').classList.contains('on')",
      );
      return r.toString().contains('true');
    } catch (_) {
      return true;
    }
  }

  Future<bool> _askExit() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        backgroundColor: Colors.white,
        // M3 는 흰 배경 위에 seed 색 틴트를 얇게 덧입힌다 — 흰색을 흰색으로 두려면 꺼야 한다.
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(22)),
        title: const Text(
          '쿵짝을 끝낼까요?',
          style: TextStyle(color: kInk, fontSize: 20, fontWeight: FontWeight.w700),
        ),
        // 광고에 대해(광고 판부터): 화면 아래 배너는 구글 애드몹이 보여 주는 광고이고,.
        content: Text(
          '광고에 대해: 화면 아래 한 줄 광고는 구글 애드몹이 보여 줘요.',
          style: TextStyle(color: kInk.withValues(alpha: 0.6), fontSize: 13),
        ),
        actionsPadding: const EdgeInsets.fromLTRB(14, 4, 14, 14),
        actions: [
          // '계속하기' 가 기본 행동이라 진하게 둔다. 실수로 끝내는 쪽이 손해가 크다.
          TextButton(
            onPressed: () => Navigator.pop(c, false),
            style: TextButton.styleFrom(foregroundColor: kInk),
            child: const Text('계속하기',
                style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
          ),
          // 보조 글자는 먹색 55% — web 의 .hint(opacity:.5) 와 같은 결.
          TextButton(
            onPressed: () => Navigator.pop(c, true),
            style: TextButton.styleFrom(
                foregroundColor: kInk.withValues(alpha: 0.55)),
            child: const Text('끝내기', style: TextStyle(fontSize: 16)),
          ),
        ],
      ),
    );
    return ok ?? false;
  }

  @override
  Widget build(BuildContext context) {
    // Flutter 버전에 따라 onPopInvokedWithResult / onPopInvoked 로 이름이 다르다.
    // 컴파일 에러가 나면 아래 콜백 이름을 바꿀 것.
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) async {
        if (didPop) return;
        if (await _isAtMenu()) {
          if (await _askExit()) SystemNavigator.pop();
        } else {
          // 게임 중이면 메뉴로 돌아간다 (셸의 '게임 고르기' 버튼을 누른 것과 같다)
          await _web.runJavaScript("document.getElementById('toMenu').click()");
        }
      },
      child: Scaffold(
        backgroundColor: kBg,
        // 배너는 게임 화면 «아래» 따로 한 줄 — 웹뷰 안(두 사람이 누르는 판)과 겹치지 않는다.
        body: SafeArea(
          child: Column(
            children: [
              Expanded(child: WebViewWidget(controller: _web)),
              const Center(child: BannerAdWidget()),
            ],
          ),
        ),
      ),
    );
  }
}
