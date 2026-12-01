import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:image_picker/image_picker.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/api/api_client.dart';

class QRScannerScreen extends StatefulWidget {
  const QRScannerScreen({Key? key}) : super(key: key);

  @override
  State<QRScannerScreen> createState() => _QRScannerScreenState();
}

class _QRScannerScreenState extends State<QRScannerScreen> {
  final MobileScannerController _scannerController = MobileScannerController();
  final ApiClient _apiClient = ApiClient();
  final ImagePicker _picker = ImagePicker();
  bool _isTorchOn = false;
  String _scanMode = "QR"; // "QR" or "BADGE"
  bool _isProcessing = false;

  void _onDetect(BarcodeCapture capture) async {
    if (_isProcessing) return;
    final List<Barcode> barcodes = capture.barcodes;
    for (final barcode in barcodes) {
      if (barcode.rawValue != null) {
        final code = barcode.rawValue!;
        setState(() => _isProcessing = true);
        await _handleCheckIn(code);
        break;
      }
    }
  }

  Future<void> _handleCheckIn(String tokenOrMatricule) async {
    try {
      final resp = _scanMode == "QR"
          ? await _apiClient.checkInQR(tokenOrMatricule, 1)
          : await _apiClient.checkInBadge(tokenOrMatricule, 1);

      if (mounted) {
        _showResultDialog(resp.data);
      }
    } catch (e) {
      if (mounted) {
        _showErrorDialog("Scan invalide ou erreur rÃ©seau : $e");
      }
    } finally {
      await Future.delayed(const Duration(seconds: 2));
      if (mounted) setState(() => _isProcessing = false);
    }
  }

  Future<void> _pickAndScanBadgeImage() async {
    final XFile? image = await _picker.pickImage(source: ImageSource.camera);
    if (image == null) return;

    setState(() => _isProcessing = true);
    try {
      final resp = await _apiClient.scanBadgeImage(image.path, 1);
      final data = resp.data;
      if (data["found"] == true && data["matched_participant"] != null) {
        final mat = data["matched_participant"]["matricule"];
        await _handleCheckIn(mat);
      } else {
        _showErrorDialog("Badge non reconnu par l'OCR Vision IA.");
      }
    } catch (e) {
      _showErrorDialog("Erreur lors de l'OCR du badge : $e");
    } finally {
      if (mounted) setState(() => _isProcessing = false);
    }
  }

  void _showResultDialog(Map<String, dynamic> data) {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (_) {
        final isWarning = data["alert_type"] == "warning";
        final color = isWarning ? AppTheme.amberAccent : AppTheme.greenAccent;
        final part = data["participant"] ?? {};

        return Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  color: color.withValues(alpha: 0.15),
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  isWarning ? LucideIcons.alertTriangle : LucideIcons.checkCircle,
                  color: color,
                  size: 32,
                ),
              ),
              const SizedBox(height: 14),
              Text(
                isWarning ? "Attention !" : "Pointage ValidÃ©",
                style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 6),
              Text(
                data["message"] ?? "",
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 13, color: AppTheme.mutedText),
              ),
              const SizedBox(height: 16),
              if (part.isNotEmpty)
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppTheme.bgSurface,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: AppTheme.borderLight),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              part["nom_complet"] ?? "",
                              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                            ),
                            Text(
                              part["nom_entreprise"] ?? "Non affiliÃ©",
                              style: const TextStyle(fontSize: 12, color: AppTheme.mutedText),
                            ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                        decoration: BoxDecoration(
                          color: AppTheme.primaryLight,
                          borderRadius: BorderRadius.circular(6),
                        ),
                        child: Text(
                          part["matricule"] ?? "",
                          style: const TextStyle(
                            color: AppTheme.primary,
                            fontWeight: FontWeight.w700,
                            fontSize: 11,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              const SizedBox(height: 20),
              ElevatedButton(
                onPressed: () => Navigator.pop(context),
                child: const Text("Continuer le scan"),
              ),
            ],
          ),
        );
      },
    );
  }

  void _showErrorDialog(String msg) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(msg), backgroundColor: Colors.redAccent),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        // Top Toolbar
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Container(
                padding: const EdgeInsets.all(3),
                decoration: BoxDecoration(
                  color: AppTheme.bgSurface,
                  borderRadius: BorderRadius.circular(30),
                ),
                child: Row(
                  children: [
                    _buildModeButton("QR Code", "QR"),
                    _buildModeButton("Badge OCR IA", "BADGE"),
                  ],
                ),
              ),
              IconButton(
                icon: Icon(
                  _isTorchOn ? LucideIcons.zap : LucideIcons.zapOff,
                  color: _isTorchOn ? AppTheme.amberAccent : AppTheme.darkText,
                ),
                onPressed: () {
                  _scannerController.toggleTorch();
                  setState(() => _isTorchOn = !_isTorchOn);
                },
              ),
            ],
          ),
        ),

        // Live Scanner Viewfinder
        Expanded(
          child: Stack(
            alignment: Alignment.center,
            children: [
              MobileScanner(
                controller: _scannerController,
                onDetect: _onDetect,
              ),

              // Scanning Reticle
              Container(
                width: 250,
                height: 250,
                decoration: BoxDecoration(
                  border: Border.all(color: Colors.white.withValues(alpha: 0.8), width: 2),
                  borderRadius: BorderRadius.circular(24),
                ),
              ),

              // Center prompt
              Positioned(
                bottom: 24,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.7),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    _scanMode == "QR"
                        ? "Placez le QR Code dans le cadre"
                        : "Cadrez le badge physique du participant",
                    style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600),
                  ),
                ),
              ),
            ],
          ),
        ),

        // Bottom Actions
        Container(
          padding: const EdgeInsets.all(16),
          color: Colors.white,
          child: Column(
            children: [
              OutlinedButton.icon(
                icon: const Icon(LucideIcons.camera),
                label: const Text("Prendre photo du Badge physique (OCR)"),
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size.fromHeight(48),
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
                onPressed: _pickAndScanBadgeImage,
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildModeButton(String text, String mode) {
    final active = _scanMode == mode;
    return GestureDetector(
      onTap: () => setState(() => _scanMode = mode),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        decoration: BoxDecoration(
          color: active ? AppTheme.primary : Colors.transparent,
          borderRadius: BorderRadius.circular(20),
        ),
        child: Text(
          text,
          style: TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w700,
            color: active ? Colors.white : AppTheme.mutedText,
          ),
        ),
      ),
    );
  }
}

