import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/api/api_client.dart';
import '../../dashboard/screens/dashboard_screen.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({Key? key}) : super(key: key);

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _identifiantController = TextEditingController(text: "formateur");
  final _passwordController = TextEditingController(text: "um6p2026!");
  bool _obscurePassword = true;
  bool _isLoading = false;
  final ApiClient _apiClient = ApiClient();

  final FocusNode _identifiantFocus = FocusNode();
  final FocusNode _passwordFocus = FocusNode();

  @override
  void initState() {
    super.initState();
    _identifiantFocus.addListener(() => setState(() {}));
    _passwordFocus.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _identifiantFocus.dispose();
    _passwordFocus.dispose();
    _identifiantController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  Future<void> _submitLogin() async {
    setState(() => _isLoading = true);
    try {
      final resp = await _apiClient.login(
        _identifiantController.text.trim(),
        _passwordController.text.trim(),
      );
      if (resp.statusCode == 200 && mounted) {
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (_) => DashboardScreen(
              role: resp.data["role"],
              identifiant: resp.data["identifiant"],
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        final errStr = e.toString();
        final isNetworkErr = errStr.contains("SocketException") ||
            errStr.contains("connection error") ||
            errStr.contains("No route to host") ||
            errStr.contains("Connection refused");
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              isNetworkErr
                  ? "Serveur inaccessible (${_apiClient.currentBaseUrl}). Touchez 'Changer' pour ajuster l'IP."
                  : "Échec d'authentification : $e",
            ),
            backgroundColor: isNetworkErr ? const Color(0xFFDC2626) : Colors.redAccent,
            behavior: SnackBarBehavior.floating,
            duration: const Duration(seconds: 8),
            action: isNetworkErr
                ? SnackBarAction(
                    label: "Changer",
                    textColor: Colors.white,
                    onPressed: _showApiConfigDialog,
                  )
                : null,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  void _showQuickRoleAndConfigSheet() {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => Padding(
        padding: const EdgeInsets.fromLTRB(24, 20, 24, 32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: AppTheme.borderLight,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 18),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  "Sélection Rapide & Réseau",
                  style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                ),
                IconButton(
                  icon: const Icon(LucideIcons.settings, size: 20, color: AppTheme.mutedText),
                  tooltip: "Configurer l'adresse API",
                  onPressed: () {
                    Navigator.pop(ctx);
                    _showApiConfigDialog();
                  },
                ),
              ],
            ),
            const SizedBox(height: 6),
            const Text(
              "Choisissez un profil institutionnel pour vous connecter :",
              style: TextStyle(fontSize: 13, color: AppTheme.mutedText),
            ),
            const SizedBox(height: 16),
            _buildRoleTile("🛡️ Sécurité & Entrée", "securite", "securite"),
            const SizedBox(height: 10),
            _buildRoleTile("👨‍🏫 Formateur & Présences", "formateur", "formateur"),
            const SizedBox(height: 10),
            _buildRoleTile("🍽️ Restauration & Badges", "restau", "restau"),
            const SizedBox(height: 16),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppTheme.bgSurface,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: AppTheme.borderLight),
              ),
              child: Row(
                children: [
                  const Icon(LucideIcons.globe, size: 16, color: AppTheme.primary),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      "Serveur API : ${_apiClient.currentBaseUrl}",
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  TextButton(
                    onPressed: () {
                      Navigator.pop(ctx);
                      _showApiConfigDialog();
                    },
                    child: const Text("Changer", style: TextStyle(fontSize: 12)),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRoleTile(String title, String subtitle, String username) {
    return InkWell(
      onTap: () {
        setState(() {
          _identifiantController.text = username;
          _passwordController.text = "um6p2026!";
        });
        Navigator.pop(context);
      },
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        decoration: BoxDecoration(
          color: AppTheme.bgSurface,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppTheme.borderLight),
        ),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                  const SizedBox(height: 2),
                  Text("Compte : $subtitle", style: const TextStyle(color: AppTheme.mutedText, fontSize: 12)),
                ],
              ),
            ),
            const Icon(LucideIcons.chevronRight, size: 18, color: AppTheme.lightText),
          ],
        ),
      ),
    );
  }

  void _showApiConfigDialog() {
    final urlController = TextEditingController(text: _apiClient.currentBaseUrl);
    bool testing = false;
    String? testResult;
    Color testColor = AppTheme.mutedText;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          title: Row(
            children: const [
              Icon(LucideIcons.server, color: AppTheme.primary, size: 22),
              SizedBox(width: 10),
              Text(
                "Configuration API",
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
              ),
            ],
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                "Adresse de base du serveur backend :",
                style: TextStyle(fontSize: 13, color: AppTheme.mutedText),
              ),
              const SizedBox(height: 8),
              TextField(
                controller: urlController,
                style: const TextStyle(fontSize: 13),
                decoration: InputDecoration(
                  hintText: "http://10.24.32.46:8000/api",
                  prefixIcon: const Icon(LucideIcons.globe, size: 18, color: AppTheme.mutedText),
                  suffixIcon: IconButton(
                    icon: testing
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(LucideIcons.activity, size: 18, color: AppTheme.primary),
                    tooltip: "Tester l'accès",
                    onPressed: testing
                        ? null
                        : () async {
                            setDialogState(() {
                              testing = true;
                              testResult = null;
                            });
                            final ok = await _apiClient.testConnection(urlController.text.trim());
                            setDialogState(() {
                              testing = false;
                              testResult = ok ? "✅ Connexion établie avec succès" : "❌ Serveur inaccessible";
                              testColor = ok ? Colors.green : Colors.red;
                            });
                          },
                  ),
                ),
              ),
              if (testResult != null) ...[
                const SizedBox(height: 8),
                Text(
                  testResult!,
                  style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: testColor),
                ),
              ],
              const SizedBox(height: 14),
              const Text(
                "Profils rapides :",
                style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AppTheme.mutedText),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  ActionChip(
                    label: const Text("Réseau LAN (10.24.32.46)", style: TextStyle(fontSize: 11)),
                    onPressed: () {
                      setDialogState(() {
                        urlController.text = ApiClient.lanUrl;
                        testResult = null;
                      });
                    },
                  ),
                  ActionChip(
                    label: const Text("Émulateur (10.0.2.2)", style: TextStyle(fontSize: 11)),
                    onPressed: () {
                      setDialogState(() {
                        urlController.text = ApiClient.emulatorUrl;
                        testResult = null;
                      });
                    },
                  ),
                  ActionChip(
                    label: const Text("Localhost / Web", style: TextStyle(fontSize: 11)),
                    onPressed: () {
                      setDialogState(() {
                        urlController.text = ApiClient.localhostUrl;
                        testResult = null;
                      });
                    },
                  ),
                ],
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text("Annuler"),
            ),
            ElevatedButton(
              onPressed: () {
                _apiClient.setBaseUrl(urlController.text.trim());
                Navigator.pop(ctx);
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text("API reconfigurée : ${_apiClient.currentBaseUrl}"),
                    backgroundColor: AppTheme.primary,
                  ),
                );
              },
              child: const Text("Enregistrer"),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: Stack(
        children: [
          SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 28.0, vertical: 20.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const SizedBox(height: 12),

                  // 1. UM6P Official Logo Badge (Exact Figma Lockup)
                  Center(
                    child: _buildUm6pLogo(),
                  ),

                  const SizedBox(height: 48),

                  // 2. "ESPACE SÉCURISÉ" Tag
                  const Text(
                    "ESPACE SÉCURISÉ",
                    style: TextStyle(
                      color: AppTheme.primary,
                      fontWeight: FontWeight.w800,
                      fontSize: 12,
                      letterSpacing: 1.5,
                    ),
                  ),
                  const SizedBox(height: 10),

                  // 3. Title "Connexion Administrateur"
                  const Text(
                    "Connexion\nAdministrateur",
                    style: TextStyle(
                      fontSize: 34,
                      fontWeight: FontWeight.w800,
                      color: AppTheme.darkText,
                      height: 1.15,
                      letterSpacing: -0.6,
                    ),
                  ),
                  const SizedBox(height: 10),

                  // 4. Subtitle
                  const Text(
                    "Entrez vos identifiants institutionnels",
                    style: TextStyle(
                      fontSize: 15,
                      color: AppTheme.mutedText,
                      fontWeight: FontWeight.w400,
                    ),
                  ),
                  const SizedBox(height: 10),

                  // Server IP Pill Indicator (Tap to configure)
                  GestureDetector(
                    onTap: _showApiConfigDialog,
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                      decoration: BoxDecoration(
                        color: AppTheme.bgSurface,
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(color: AppTheme.borderLight),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Container(
                            width: 7,
                            height: 7,
                            decoration: const BoxDecoration(
                              color: AppTheme.primary,
                              shape: BoxShape.circle,
                            ),
                          ),
                          const SizedBox(width: 6),
                          Text(
                            "Serveur : ${_apiClient.currentBaseUrl.replaceAll('/api', '')}",
                            style: const TextStyle(
                              fontSize: 11,
                              color: AppTheme.mutedText,
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                          const SizedBox(width: 5),
                          const Icon(LucideIcons.pencil, size: 11, color: AppTheme.mutedText),
                        ],
                      ),
                    ),
                  ),

                  const SizedBox(height: 28),

                  // 5. Input Field 1: Identifiant (Figma Stacked Card)
                  _buildFigmaInputField(
                    label: "Identifiant",
                    controller: _identifiantController,
                    focusNode: _identifiantFocus,
                    hintText: "Identifiant",
                    suffixIcon: const Icon(LucideIcons.mail, size: 20, color: Color(0xFF9CA3AF)),
                  ),

                  const SizedBox(height: 16),

                  // 6. Input Field 2: Mot de passe (Figma Stacked Card)
                  _buildFigmaInputField(
                    label: "Mot de passe",
                    controller: _passwordController,
                    focusNode: _passwordFocus,
                    hintText: "••••••••••",
                    obscureText: _obscurePassword,
                    suffixIcon: IconButton(
                      icon: Icon(
                        _obscurePassword ? LucideIcons.eye : LucideIcons.eyeOff,
                        size: 20,
                        color: const Color(0xFF9CA3AF),
                      ),
                      onPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                    ),
                  ),

                  const SizedBox(height: 12),

                  // 7. Forgot password (Right-aligned text link)
                  Align(
                    alignment: Alignment.centerRight,
                    child: GestureDetector(
                      onTap: () {},
                      child: const Text(
                        "Mot de passe oublié ?",
                        style: TextStyle(
                          color: AppTheme.mutedText,
                          fontSize: 13,
                          fontWeight: FontWeight.w500,
                        ),
                      ),
                    ),
                  ),

                  const SizedBox(height: 32),

                  // 8. "Se connecter" Button with glowing Figma shadow
                  Container(
                    width: double.infinity,
                    height: 56,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(16),
                      boxShadow: [
                        BoxShadow(
                          color: AppTheme.primary.withValues(alpha: 0.38),
                          blurRadius: 18,
                          offset: const Offset(0, 8),
                          spreadRadius: 1,
                        ),
                      ],
                    ),
                    child: ElevatedButton(
                      onPressed: _isLoading ? null : _submitLogin,
                      style: ElevatedButton.styleFrom(
                        backgroundColor: AppTheme.primary,
                        foregroundColor: Colors.white,
                        elevation: 0,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(16),
                        ),
                      ),
                      child: _isLoading
                          ? const SizedBox(
                              height: 22,
                              width: 22,
                              child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2.5),
                            )
                          : const Text(
                              "Se connecter",
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.w700,
                                letterSpacing: 0.2,
                              ),
                            ),
                    ),
                  ),

                  const SizedBox(height: 60),
                ],
              ),
            ),
          ),

          // 9. Floating Bottom-Right Action Button (from Figma mockup)
          Positioned(
            bottom: 24,
            right: 24,
            child: Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: AppTheme.fabDark,
                shape: BoxShape.circle,
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.2),
                    blurRadius: 10,
                    offset: const Offset(0, 4),
                  ),
                ],
              ),
              child: IconButton(
                padding: EdgeInsets.zero,
                icon: const Icon(
                  Icons.grid_view_rounded,
                  color: Colors.white,
                  size: 20,
                ),
                tooltip: "Options & Rôles",
                onPressed: _showQuickRoleAndConfigSheet,
              ),
            ),
          ),
        ],
      ),
    );
  }

  // UM6P Official Logo: 4 separated square tiles + 3-line subtext
  Widget _buildUm6pLogo() {
    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            _buildLogoTile("U"),
            const SizedBox(width: 4),
            _buildLogoTile("M"),
            const SizedBox(width: 4),
            _buildLogoTile("6"),
            const SizedBox(width: 4),
            _buildLogoTile("P"),
          ],
        ),
        const SizedBox(height: 6),
        const Text(
          "University\nMohammed VI\nPolytechnic",
          textAlign: TextAlign.left,
          style: TextStyle(
            fontSize: 10,
            fontWeight: FontWeight.w500,
            color: Color(0xFF4B5563),
            height: 1.15,
            letterSpacing: 0.1,
          ),
        ),
      ],
    );
  }

  Widget _buildLogoTile(String letter) {
    return Container(
      width: 28,
      height: 28,
      decoration: BoxDecoration(
        color: AppTheme.primary,
        borderRadius: BorderRadius.circular(2),
      ),
      alignment: Alignment.center,
      child: Text(
        letter,
        style: const TextStyle(
          color: Colors.white,
          fontSize: 16,
          fontWeight: FontWeight.w900,
          height: 1.0,
        ),
      ),
    );
  }

  // Unified Figma Input Card: Label inside at top, text input below, icon on right
  Widget _buildFigmaInputField({
    required String label,
    required TextEditingController controller,
    required FocusNode focusNode,
    required String hintText,
    required Widget suffixIcon,
    bool obscureText = false,
  }) {
    final bool isFocused = focusNode.hasFocus;
    return Container(
      padding: const EdgeInsets.fromLTRB(18, 12, 16, 12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: isFocused ? AppTheme.primary : AppTheme.borderLight,
          width: isFocused ? 1.5 : 1.2,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 4,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  label,
                  style: const TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF6B7280),
                    letterSpacing: 0.2,
                  ),
                ),
                const SizedBox(height: 2),
                TextField(
                  controller: controller,
                  focusNode: focusNode,
                  obscureText: obscureText,
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w500,
                    color: AppTheme.darkText,
                  ),
                  decoration: InputDecoration(
                    isDense: true,
                    contentPadding: EdgeInsets.zero,
                    border: InputBorder.none,
                    enabledBorder: InputBorder.none,
                    focusedBorder: InputBorder.none,
                    hintText: hintText,
                    hintStyle: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w400,
                      color: Color(0xFF9CA3AF),
                    ),
                  ),
                ),
              ],
            ),
          ),
          suffixIcon,
        ],
      ),
    );
  }
}
