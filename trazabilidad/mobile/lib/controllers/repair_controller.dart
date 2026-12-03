import 'package:flutter/foundation.dart';
import '../models/repair_model.dart';
import 'repair_service.dart';

/// CU-041: "Mis reparaciones" del consumidor.
class RepairController extends ChangeNotifier {
  List<RepairModel> repairs = [];
  bool isLoading = false;
  String? errorMessage;

  Future<void> loadRepairs() async {
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      repairs = await RepairService.fetchMine();
    } catch (e) {
      errorMessage = e.toString().replaceFirst('Exception: ', '');
    } finally {
      isLoading = false;
      notifyListeners();
    }
  }
}
