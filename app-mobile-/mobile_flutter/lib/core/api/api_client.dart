import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class ApiClient {
  static const String emulatorUrl = "http://10.0.2.2:8000/api";
  static const String localhostUrl = "http://127.0.0.1:8000/api";
  static const String lanUrl = "http://10.24.32.46:8000/api";

  static String get defaultBaseUrl {
    if (kIsWeb) return localhostUrl;
    return lanUrl; // Connect directly to host PC LAN IP (10.24.32.46:8000) for real smartphone devices
  }

  static final ApiClient _instance = ApiClient._internal();
  factory ApiClient() => _instance;

  final Dio dio;
  final FlutterSecureStorage storage = const FlutterSecureStorage();
  String _currentBaseUrl = defaultBaseUrl;

  String get currentBaseUrl => _currentBaseUrl;

  ApiClient._internal()
      : dio = Dio(
          BaseOptions(
            baseUrl: defaultBaseUrl,
            connectTimeout: const Duration(seconds: 10),
            receiveTimeout: const Duration(seconds: 20),
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
          ),
        ) {
    _initStoredUrl();
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          final token = await storage.read(key: "jwt_token");
          if (token != null && token.isNotEmpty) {
            options.headers["Authorization"] = "Bearer $token";
          }
          return handler.next(options);
        },
        onError: (DioException e, handler) async {
          if (e.response?.statusCode == 401) {
            await storage.deleteAll();
          }
          return handler.next(e);
        },
      ),
    );
  }

  Future<void> _initStoredUrl() async {
    try {
      final savedUrl = await storage.read(key: "custom_api_url");
      if (savedUrl != null && savedUrl.isNotEmpty) {
        // Automatically migrate away from obsolete emulator loopback on physical phones
        if (savedUrl.contains("10.0.2.2")) {
          setBaseUrl(lanUrl);
        } else {
          setBaseUrl(savedUrl);
        }
      } else {
        setBaseUrl(defaultBaseUrl);
      }
    } catch (_) {
      setBaseUrl(defaultBaseUrl);
    }
  }

  void setBaseUrl(String newUrl) {
    var clean = newUrl.trim();
    if (clean.endsWith("/")) {
      clean = clean.substring(0, clean.length - 1);
    }
    _currentBaseUrl = clean.endsWith("/api") ? clean : "$clean/api";
    dio.options.baseUrl = _currentBaseUrl;
    try {
      storage.write(key: "custom_api_url", value: _currentBaseUrl);
    } catch (_) {}
  }

  Future<bool> testConnection([String? testUrl]) async {
    try {
      final target = testUrl ?? _currentBaseUrl;
      final rootUrl = target.replaceAll(RegExp(r'/api/?$'), '');
      final testDio = Dio(BaseOptions(
        connectTimeout: const Duration(seconds: 4),
        receiveTimeout: const Duration(seconds: 4),
      ));
      final resp = await testDio.get("$rootUrl/health");
      return resp.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  // Auth Methods
  Future<Response> login(String identifiant, String motDePasse) async {
    final response = await dio.post(
      "/auth/login",
      data: {
        "identifiant": identifiant,
        "mot_de_passe": motDePasse,
      },
    );
    if (response.statusCode == 200) {
      final token = response.data["access_token"];
      final role = response.data["role"];
      await storage.write(key: "jwt_token", value: token);
      await storage.write(key: "user_role", value: role);
      await storage.write(key: "identifiant", value: identifiant);
    }
    return response;
  }

  // QR Check-in
  Future<Response> checkInQR(String tokenQr, int formationId) {
    return dio.post(
      "/pointages/checkin-qr",
      data: {
        "token_qr": tokenQr,
        "id_formation": formationId,
      },
    );
  }

  // Physical Badge Check-in
  Future<Response> checkInBadge(String matricule, int formationId) {
    return dio.post(
      "/pointages/checkin-badge",
      data: {
        "matricule": matricule,
        "id_formation": formationId,
      },
    );
  }

  // Physical Badge Image OCR
  Future<Response> scanBadgeImage(String imagePath, int formationId) async {
    final formData = FormData.fromMap({
      "file": await MultipartFile.fromFile(imagePath),
      "id_formation": formationId,
    });
    return dio.post("/vision/badge-scan", data: formData);
  }

  // Handwritten Sheet OCR
  Future<Response> scanHandwrittenSheet(String imagePath, int formationId) async {
    final formData = FormData.fromMap({
      "file": await MultipartFile.fromFile(imagePath),
      "id_formation": formationId,
    });
    return dio.post("/vision/sheet-scan", data: formData);
  }

  // Batch commit from OCR sheet
  Future<Response> commitSheetAttendance(int formationId, List<int> participantIds) {
    return dio.post(
      "/vision/sheet-commit",
      data: {
        "id_formation": formationId,
        "participant_ids": participantIds,
      },
    );
  }

  // Stats & List
  Future<Response> getStats(int formationId) {
    return dio.get("/pointages/stats", queryParameters: {"id_formation": formationId});
  }

  Future<Response> getPointagesList(int formationId) {
    return dio.get("/pointages/list", queryParameters: {"id_formation": formationId});
  }
}
