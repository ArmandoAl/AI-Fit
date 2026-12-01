import 'package:flutter/material.dart';

import 'core/theme/app_theme.dart';
import 'features/outfit/presentation/pages/hybrid_tryon_page.dart';

// Isolated synthetic preview: no session, personal data or remote initialization.
void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(
    MaterialApp(
      title: 'AI Fit · Demo del probador',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.darkTheme,
      home: const HybridTryOnPage(),
    ),
  );
}
