import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/api/api_client.dart';
import '../../scanner/screens/qr_scanner_screen.dart';
import '../../ocr/screens/sheet_ocr_screen.dart';
import '../../attendance/screens/attendance_list_screen.dart';
import '../../auth/screens/login_screen.dart';

class DashboardScreen extends StatefulWidget {
  final String role;
  final String identifiant;

  const DashboardScreen({
    Key? key,
    required this.role,
    required this.identifiant,
  }) : super(key: key);

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  final ApiClient _apiClient = ApiClient();
  int _currentIndex = 0;
  Map<String, dynamic> _stats = {
    "total_inscrits": 13,
    "total_entrees_cci": 9,
    "total_presences_session": 6,
    "total_repas_servis": 6,
  };

  @override
  void initState() {
    super.initState();
    _fetchStats();
  }

  Future<void> _fetchStats() async {
    try {
      final resp = await _apiClient.getStats(1);
      if (resp.statusCode == 200 && mounted) {
        setState(() {
          _stats = resp.data;
        });
      }
    } catch (e) {
      // ignore
    }
  }

  String _getRoleFullName() {
    switch (widget.role) {
      case "SECURITE":
        return "ContrÃ´le EntrÃ©e CCI";
      case "FORMATEUR":
        return "Formateur / Enseignant (Salle)";
      case "RESTAU":
        return "Gestionnaire Restauration";
      default:
        return widget.role;
    }
  }

  String _getRoleShort() {
    switch (widget.role) {
      case "SECURITE": return "SEC";
      case "FORMATEUR": return "FMT";
      case "RESTAU": return "RES";
      default: return "ADM";
    }
  }

  @override
  Widget build(BuildContext context) {
    final List<Widget> pages = [
      _buildHomeView(),
      const QRScannerScreen(),
      const SheetOCRScreen(),
      const AttendanceListScreen(),
    ];

    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: pages[_currentIndex],
      ),
      bottomNavigationBar: Container(
        decoration: const BoxDecoration(
          border: Border(top: BorderSide(color: AppTheme.borderLight, width: 1)),
        ),
        child: BottomNavigationBar(
          currentIndex: _currentIndex,
          onTap: (index) => setState(() => _currentIndex = index),
          selectedItemColor: AppTheme.primary,
          unselectedItemColor: AppTheme.lightText,
          selectedFontSize: 11,
          unselectedFontSize: 11,
          type: BottomNavigationBarType.fixed,
          backgroundColor: Colors.white,
          elevation: 0,
          items: const [
            BottomNavigationBarItem(
              icon: Icon(LucideIcons.layoutGrid),
              label: "Accueil",
            ),
            BottomNavigationBarItem(
              icon: Icon(LucideIcons.scan),
              label: "Scanner",
            ),
            BottomNavigationBarItem(
              icon: Icon(LucideIcons.fileCheck),
              label: "Ã‰margement",
            ),
            BottomNavigationBarItem(
              icon: Icon(LucideIcons.users),
              label: "PrÃ©sences",
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildHomeView() {
    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header Bar
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Container(
                    width: 44,
                    height: 44,
                    decoration: BoxDecoration(
                      color: AppTheme.primary,
                      borderRadius: BorderRadius.circular(14),
                      boxShadow: [
                        BoxShadow(
                          color: AppTheme.primary.withValues(alpha: 0.3),
                          blurRadius: 8,
                          offset: const Offset(0, 4),
                        ),
                      ],
                    ),
                    child: Center(
                      child: Text(
                        _getRoleShort(),
                        style: const TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.w900,
                          fontSize: 14,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        widget.identifiant,
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w700,
                          color: AppTheme.darkText,
                        ),
                      ),
                      Text(
                        _getRoleFullName(),
                        style: const TextStyle(
                          fontSize: 12,
                          color: AppTheme.mutedText,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
              IconButton(
                icon: const Icon(LucideIcons.logOut, size: 20, color: AppTheme.darkText),
                onPressed: () {
                  Navigator.pushReplacement(
                    context,
                    MaterialPageRoute(builder: (_) => const LoginScreen()),
                  );
                },
              ),
            ],
          ),

          const SizedBox(height: 20),

          // Active Formation Banner
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF1E293B), Color(0xFF0F172A)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(24),
              boxShadow: [
                BoxShadow(
                  color: const Color(0xFF0F172A).withValues(alpha: 0.3),
                  blurRadius: 15,
                  offset: const Offset(0, 8),
                ),
              ],
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      decoration: BoxDecoration(
                        color: Colors.green.withValues(alpha: 0.2),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: const Text(
                        "SESSION ACTIVE",
                        style: TextStyle(
                          color: Color(0xFF34D399),
                          fontSize: 10,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 1.0,
                        ),
                      ),
                    ),
                    const Row(
                      children: [
                        Icon(LucideIcons.mapPin, size: 14, color: Color(0xFF94A3B8)),
                        SizedBox(width: 4),
                        Text(
                          "Salle Turing",
                          style: TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                        ),
                      ],
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                const Text(
                  "IA & Vision par Ordinateur (Industrie 4.0)",
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                    height: 1.3,
                  ),
                ),
                const SizedBox(height: 12),
                Row(
                  children: const [
                    Icon(LucideIcons.calendar, size: 13, color: Color(0xFF94A3B8)),
                    SizedBox(width: 4),
                    Text("Aujourd'hui", style: TextStyle(color: Color(0xFF94A3B8), fontSize: 11)),
                    SizedBox(width: 14),
                    Icon(LucideIcons.clock, size: 13, color: Color(0xFF94A3B8)),
                    SizedBox(width: 4),
                    Text("09:00 - 17:30", style: TextStyle(color: Color(0xFF94A3B8), fontSize: 11)),
                  ],
                ),
              ],
            ),
          ),

          const SizedBox(height: 20),

          // Real-time Stats Grid
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            crossAxisSpacing: 12,
            mainAxisSpacing: 12,
            childAspectRatio: 2.1,
            children: [
              _buildStatCard("Inscrits", "${_stats['total_inscrits'] ?? 13}", LucideIcons.users, AppTheme.primaryLight, AppTheme.primary),
              _buildStatCard("EntrÃ©es CCI", "${_stats['total_entrees_cci'] ?? 9}", LucideIcons.shieldCheck, const Color(0xFFECFDF5), AppTheme.greenAccent),
              _buildStatCard("En Salle", "${_stats['total_presences_session'] ?? 6}", LucideIcons.presentation, const Color(0xFFEFF6FF), AppTheme.blueAccent),
              _buildStatCard("Repas Servis", "${_stats['total_repas_servis'] ?? 6}", LucideIcons.utensils, const Color(0xFFF5F3FF), AppTheme.purpleAccent),
            ],
          ),

          const SizedBox(height: 24),

          // Quick Action Cards
          const Text(
            "Actions Rapides",
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: AppTheme.darkText,
            ),
          ),
          const SizedBox(height: 12),

          _buildActionCard(
            title: "Scanner Direct (QR & Badge)",
            subtitle: "Validation instantanÃ©e camÃ©ra & OCR",
            icon: LucideIcons.qrCode,
            isPrimary: true,
            onTap: () => setState(() => _currentIndex = 1),
          ),
          const SizedBox(height: 10),
          _buildActionCard(
            title: "Feuille d'Ã‰margement (Vision IA)",
            subtitle: "Extraction manuscrite & validation en lot",
            icon: LucideIcons.sparkles,
            isPrimary: false,
            onTap: () => setState(() => _currentIndex = 2),
          ),
          const SizedBox(height: 10),
          _buildActionCard(
            title: "Liste des PrÃ©sences",
            subtitle: "Suivi en direct & inscription sur place",
            icon: LucideIcons.clipboardList,
            isPrimary: false,
            onTap: () => setState(() => _currentIndex = 3),
          ),
        ],
      ),
    );
  }

  Widget _buildStatCard(String label, String value, IconData icon, Color bgColor, Color iconColor) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppTheme.borderLight),
      ),
      child: Row(
        children: [
          Container(
            width: 38,
            height: 38,
            decoration: BoxDecoration(
              color: bgColor,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, size: 18, color: iconColor),
          ),
          const SizedBox(width: 10),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                value,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                  color: AppTheme.darkText,
                ),
              ),
              Text(
                label,
                style: const TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.w600,
                  color: AppTheme.mutedText,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildActionCard({
    required String title,
    required String subtitle,
    required IconData icon,
    required bool isPrimary,
    required VoidCallback onTap,
  }) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: isPrimary ? AppTheme.primaryLight : Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: isPrimary ? AppTheme.primary.withValues(alpha: 0.3) : AppTheme.borderLight,
          ),
        ),
        child: Row(
          children: [
            Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                color: isPrimary ? AppTheme.primary : AppTheme.bgSurface,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(
                icon,
                color: isPrimary ? Colors.white : AppTheme.darkText,
                size: 20,
              ),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.darkText,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    subtitle,
                    style: const TextStyle(
                      fontSize: 12,
                      color: AppTheme.mutedText,
                    ),
                  ),
                ],
              ),
            ),
            const Icon(LucideIcons.chevronRight, size: 18, color: AppTheme.lightText),
          ],
        ),
      ),
    );
  }
}

