import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

class AppTheme {
  // Brand Terracotta Orange-Red from Figma Make design (#D04A26)
  static const Color primary = Color(0xFFD04A26);
  static const Color primaryDark = Color(0xFFB83D1C);
  static const Color primaryLight = Color(0xFFFDEEE9);

  static const Color darkText = Color(0xFF18181B);
  static const Color mutedText = Color(0xFF71717A);
  static const Color lightText = Color(0xFF9CA3AF);

  static const Color bgSurface = Color(0xFFFAFAFA);
  static const Color bgCard = Colors.white;
  static const Color borderLight = Color(0xFFE4E4E7);
  static const Color fabDark = Color(0xFF4A4B4D);

  static const Color greenAccent = Color(0xFF10B981);
  static const Color blueAccent = Color(0xFF2563EB);
  static const Color purpleAccent = Color(0xFF7C3AED);
  static const Color amberAccent = Color(0xFFD97706);

  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      scaffoldBackgroundColor: Colors.white,
      primaryColor: primary,
      colorScheme: ColorScheme.fromSeed(
        seedColor: primary,
        primary: primary,
        secondary: primaryDark,
        surface: bgSurface,
      ),
      textTheme: GoogleFonts.plusJakartaSansTextTheme().copyWith(
        displayLarge: GoogleFonts.plusJakartaSans(
          fontSize: 32,
          fontWeight: FontWeight.w800,
          color: darkText,
          letterSpacing: -0.5,
        ),
        headlineMedium: GoogleFonts.plusJakartaSans(
          fontSize: 20,
          fontWeight: FontWeight.w700,
          color: darkText,
        ),
        bodyLarge: GoogleFonts.plusJakartaSans(
          fontSize: 15,
          color: darkText,
        ),
        bodyMedium: GoogleFonts.plusJakartaSans(
          fontSize: 14,
          color: mutedText,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: primary,
          foregroundColor: Colors.white,
          elevation: 0,
          minimumSize: const Size.fromHeight(54),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
          ),
          textStyle: GoogleFonts.plusJakartaSans(
            fontSize: 16,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    );
  }
}
