import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/api/api_client.dart';

class AttendanceListScreen extends StatefulWidget {
  const AttendanceListScreen({Key? key}) : super(key: key);

  @override
  State<AttendanceListScreen> createState() => _AttendanceListScreenState();
}

class _AttendanceListScreenState extends State<AttendanceListScreen> {
  final ApiClient _apiClient = ApiClient();
  List<dynamic> _pointages = [];
  List<dynamic> _filteredPointages = [];
  String _activeFilter = "all";
  final TextEditingController _searchController = TextEditingController();

  @override
  void initState() {
    super.initState();
    _loadList();
  }

  Future<void> _loadList() async {
    try {
      final resp = await _apiClient.getPointagesList(1);
      if (resp.statusCode == 200 && mounted) {
        setState(() {
          _pointages = resp.data;
          _applyFilter();
        });
      }
    } catch (e) {
      // ignore
    }
  }

  void _applyFilter() {
    List<dynamic> list = List.from(_pointages);
    if (_activeFilter == "cci") {
      list = list.where((p) => p["entree_cci"] == true).toList();
    } else if (_activeFilter == "session") {
      list = list.where((p) => p["session"] == true).toList();
    } else if (_activeFilter == "resto") {
      list = list.where((p) => p["resto"] == true).toList();
    }

    final query = _searchController.text.trim().toLowerCase();
    if (query.isNotEmpty) {
      list = list.where((p) {
        final nom = (p["nom_participant"] ?? "").toLowerCase();
        final mat = (p["matricule"] ?? "").toLowerCase();
        final ent = (p["nom_entreprise"] ?? "").toLowerCase();
        return nom.contains(query) || mat.contains(query) || ent.contains(query);
      }).toList();
    }

    setState(() {
      _filteredPointages = list;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                "PrÃ©sences & Inscriptions",
                style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: AppTheme.darkText),
              ),
              IconButton(
                icon: const Icon(LucideIcons.userPlus, color: AppTheme.primary),
                onPressed: () {},
              ),
            ],
          ),
        ),

        // Search Input
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: TextField(
            controller: _searchController,
            onChanged: (_) => _applyFilter(),
            decoration: InputDecoration(
              hintText: "Rechercher participant, matricule...",
              prefixIcon: const Icon(LucideIcons.search, size: 18, color: AppTheme.lightText),
              contentPadding: const EdgeInsets.symmetric(vertical: 12),
            ),
          ),
        ),

        const SizedBox(height: 12),

        // Filter Pills
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: Row(
            children: [
              _buildFilterPill("Tous (${_pointages.length})", "all"),
              const SizedBox(width: 8),
              _buildFilterPill("EntrÃ©e CCI (${_pointages.where((p) => p['entree_cci'] == true).length})", "cci"),
              const SizedBox(width: 8),
              _buildFilterPill("En Salle (${_pointages.where((p) => p['session'] == true).length})", "session"),
              const SizedBox(width: 8),
              _buildFilterPill("Resto (${_pointages.where((p) => p['resto'] == true).length})", "resto"),
            ],
          ),
        ),

        const SizedBox(height: 14),

        // List
        Expanded(
          child: ListView.separated(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 6),
            itemCount: _filteredPointages.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (context, index) {
              final p = _filteredPointages[index];
              return Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: AppTheme.borderLight),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              p["nom_participant"] ?? "",
                              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                            ),
                            Text(
                              p["nom_entreprise"] ?? "Non affiliÃ©",
                              style: const TextStyle(fontSize: 12, color: AppTheme.mutedText),
                            ),
                          ],
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                          decoration: BoxDecoration(
                            color: AppTheme.primaryLight,
                            borderRadius: BorderRadius.circular(4),
                          ),
                          child: Text(
                            p["matricule"] ?? "",
                            style: const TextStyle(
                              color: AppTheme.primary,
                              fontWeight: FontWeight.w700,
                              fontSize: 11,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        _buildStatusBadge("CCI", p["entree_cci"] == true, AppTheme.greenAccent),
                        const SizedBox(width: 6),
                        _buildStatusBadge("Salle (${p['nb_presences_salle'] ?? 0})", p["session"] == true, AppTheme.blueAccent),
                        const SizedBox(width: 6),
                        _buildStatusBadge("Resto (${p['nb_passages_resto'] ?? 0})", p["resto"] == true, AppTheme.purpleAccent),
                      ],
                    ),
                  ],
                ),
              );
            },
          ),
        ),
      ],
    );
  }

  Widget _buildFilterPill(String label, String key) {
    final active = _activeFilter == key;
    return GestureDetector(
      onTap: () {
        setState(() => _activeFilter = key);
        _applyFilter();
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
        decoration: BoxDecoration(
          color: active ? AppTheme.darkText : Colors.white,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: active ? AppTheme.darkText : AppTheme.borderLight),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 12,
            fontWeight: FontWeight.w600,
            color: active ? Colors.white : AppTheme.mutedText,
          ),
        ),
      ),
    );
  }

  Widget _buildStatusBadge(String text, bool active, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: active ? color.withValues(alpha: 0.12) : AppTheme.bgSurface,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: active ? color : AppTheme.borderLight),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.w700,
          color: active ? color : AppTheme.mutedText,
        ),
      ),
    );
  }
}

