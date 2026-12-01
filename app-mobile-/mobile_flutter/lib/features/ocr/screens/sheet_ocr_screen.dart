import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import 'package:image_picker/image_picker.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/api/api_client.dart';

class SheetOCRScreen extends StatefulWidget {
  const SheetOCRScreen({Key? key}) : super(key: key);

  @override
  State<SheetOCRScreen> createState() => _SheetOCRScreenState();
}

class _SheetOCRScreenState extends State<SheetOCRScreen> {
  final ApiClient _apiClient = ApiClient();
  final ImagePicker _picker = ImagePicker();
  bool _isLoading = false;
  List<dynamic> _rows = [];
  int _totalDetected = 0;
  int _totalMatched = 0;

  Future<void> _captureAndScanSheet() async {
    final XFile? image = await _picker.pickImage(source: ImageSource.camera);
    if (image == null) return;

    setState(() => _isLoading = true);
    try {
      final resp = await _apiClient.scanHandwrittenSheet(image.path, 1);
      final data = resp.data;
      setState(() {
        _totalDetected = data["total_detected"] ?? 0;
        _totalMatched = data["total_matched"] ?? 0;
        _rows = data["rows"] ?? [];
      });
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Erreur analyse OCR : $e"), backgroundColor: Colors.redAccent),
      );
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Future<void> _commitAttendance() async {
    final selectedIds = _rows
        .where((r) => r["selected_for_commit"] == true && r["id_participant"] != null)
        .map<int>((r) => r["id_participant"] as int)
        .toList();

    if (selectedIds.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text("Aucun participant sélectionné")),
      );
      return;
    }

    setState(() => _isLoading = true);
    try {
      final resp = await _apiClient.commitSheetAttendance(1, selectedIds);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(resp.data["message"] ?? "Présences validées"),
            backgroundColor: AppTheme.greenAccent,
          ),
        );
        setState(() {
          _rows = [];
        });
      }
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text("Erreur lors de la validation : $e"), backgroundColor: Colors.redAccent),
      );
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            "Émargement Vision IA",
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: AppTheme.darkText),
          ),
          const SizedBox(height: 16),

          // Upload Hero
          Container(
            padding: const EdgeInsets.all(24),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(20),
              border: Border.all(color: AppTheme.borderLight),
            ),
            child: Column(
              children: [
                Container(
                  width: 56,
                  height: 56,
                  decoration: BoxDecoration(
                    color: AppTheme.primaryLight,
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: const Icon(LucideIcons.fileText, color: AppTheme.primary, size: 28),
                ),
                const SizedBox(height: 14),
                const Text(
                  "Feuille d'émargement manuscrite",
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 6),
                const Text(
                  "Photographiez la feuille de signatures physique pour extraire et valider les présences automatiquement via Gemini 2.5 Flash.",
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 12, color: AppTheme.mutedText),
                ),
                const SizedBox(height: 20),
                ElevatedButton.icon(
                  icon: const Icon(LucideIcons.camera, size: 18),
                  label: const Text("Photographier la feuille"),
                  onPressed: _isLoading ? null : _captureAndScanSheet,
                ),
              ],
            ),
          ),

          const SizedBox(height: 20),

          if (_isLoading)
            const Center(
              child: Padding(
                padding: EdgeInsets.all(32.0),
                child: Column(
                  children: [
                    CircularProgressIndicator(color: AppTheme.primary),
                    SizedBox(height: 12),
                    Text("Analyse en cours par l'Agent Vision AI...", style: TextStyle(fontWeight: FontWeight.w600)),
                  ],
                ),
              ),
            ),

          if (_rows.isNotEmpty && !_isLoading) ...[
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text("Résultats détectés", style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: const Color(0xFFECFDF5),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    "$_totalMatched / $_totalDetected matchés",
                    style: const TextStyle(color: AppTheme.greenAccent, fontWeight: FontWeight.w700, fontSize: 11),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),

            ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: _rows.length,
              separatorBuilder: (_, __) => const SizedBox(height: 8),
              itemBuilder: (context, index) {
                final r = _rows[index];
                final isMatched = r["is_matched"] == true;
                final isSigned = r["a_signe"] == true;
                final dejaPresent = r["deja_present"] == true;

                return Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: AppTheme.borderLight),
                  ),
                  child: Row(
                    children: [
                      Checkbox(
                        value: r["selected_for_commit"] ?? false,
                        activeColor: AppTheme.primary,
                        onChanged: (!isMatched || dejaPresent)
                            ? null
                            : (val) {
                                setState(() {
                                  r["selected_for_commit"] = val;
                                });
                              },
                      ),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              r["nom_detecte"] ?? "",
                              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                            ),
                            Text(
                              isMatched
                                  ? (dejaPresent ? "${r['nom_complet_db']} (Déjà présent)" : r['nom_complet_db'])
                                  : "Non trouvé dans la base",
                              style: TextStyle(
                                fontSize: 12,
                                color: isMatched ? AppTheme.greenAccent : Colors.redAccent,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ],
                        ),
                      ),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          Text(
                            isSigned ? "✓ Signé" : "Non signé",
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              color: isSigned ? AppTheme.greenAccent : AppTheme.lightText,
                            ),
                          ),
                          Text(
                            "${r['similarity_score']}%",
                            style: const TextStyle(fontSize: 11, color: AppTheme.mutedText),
                          ),
                        ],
                      ),
                    ],
                  ),
                );
              },
            ),

            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: _commitAttendance,
              child: const Text("Valider les présences en lot"),
            ),
          ],
        ],
      ),
    );
  }
}
