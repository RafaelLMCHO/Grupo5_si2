import 'dart:convert';
import 'package:http/http.dart' as http;
import '../core/api_config.dart';
import '../core/secure_storage.dart';
import '../models/repair_model.dart';

class RepairService {
  static Future<Map<String, String>> _getHeaders() async {
    final token = await SecureStorageService.getToken();
    return {
      'Content-Type': 'application/json',
      if (token != null) 'Authorization': 'Bearer $token',
    };
  }

  /// Reparaciones del consumidor autenticado (más recientes primero), ya con sus repuestos.
  static Future<List<RepairModel>> fetchMine() async {
    final response = await http
        .get(Uri.parse('${ApiConfig.repairsMine}?limit=100'), headers: await _getHeaders())
        .timeout(const Duration(seconds: 10));
    final body = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode == 200) {
      return (body['items'] as List? ?? [])
          .map((e) => RepairModel.fromJson(e as Map<String, dynamic>))
          .toList();
    }
    throw Exception(body['detail'] ?? 'Error al cargar tus reparaciones');
  }
}
