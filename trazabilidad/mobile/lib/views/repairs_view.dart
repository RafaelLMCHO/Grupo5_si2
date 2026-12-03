import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../controllers/repair_controller.dart';
import '../models/repair_model.dart';

const _fondo = Color(0xFF0F172A);
const _tarjeta = Color(0xFF1E293B);
const _acento = Color(0xFF38BDF8);
const _tenue = Color(0xFF94A3B8);

Color _colorEstado(String estado) {
  switch (estado) {
    case 'recibido':
      return const Color(0xFF38BDF8);
    case 'en_diagnostico':
      return const Color(0xFFFBBF24);
    case 'en_reparacion':
      return const Color(0xFFA78BFA);
    case 'listo':
      return const Color(0xFF34D399);
    case 'rechazado':
      return const Color(0xFFF87171);
    default:
      return const Color(0xFF94A3B8); // entregado
  }
}

/// CU-041: reparaciones del consumidor en servicio técnico.
class RepairsView extends StatefulWidget {
  final RepairController controller;

  const RepairsView({super.key, required this.controller});

  @override
  State<RepairsView> createState() => _RepairsViewState();
}

class _RepairsViewState extends State<RepairsView> {
  @override
  void initState() {
    super.initState();
    widget.controller.loadRepairs();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _fondo,
      appBar: AppBar(
        backgroundColor: _tarjeta,
        title: const Text('Mis Reparaciones (CU-041)', style: TextStyle(color: Colors.white, fontSize: 18)),
        iconTheme: const IconThemeData(color: _acento),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh, color: _acento),
            tooltip: 'Actualizar',
            onPressed: () => widget.controller.loadRepairs(),
          ),
        ],
      ),
      body: ListenableBuilder(
        listenable: widget.controller,
        builder: (context, _) {
          final c = widget.controller;
          if (c.isLoading && c.repairs.isEmpty) {
            return const Center(child: CircularProgressIndicator(color: _acento));
          }
          if (c.errorMessage != null) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.error_outline, color: Color(0xFFF87171), size: 48),
                    const SizedBox(height: 12),
                    Text(c.errorMessage!, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFFFCA5A5))),
                    const SizedBox(height: 16),
                    ElevatedButton(
                      style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7)),
                      onPressed: () => c.loadRepairs(),
                      child: const Text('Reintentar', style: TextStyle(color: Colors.white)),
                    ),
                  ],
                ),
              ),
            );
          }
          return RefreshIndicator(
            color: _acento,
            onRefresh: () => c.loadRepairs(),
            child: c.repairs.isEmpty
                ? ListView(
                    // ListView para que el pull-to-refresh funcione también con la lista vacía
                    children: const [
                      SizedBox(height: 120),
                      Center(
                        child: Padding(
                          padding: EdgeInsets.symmetric(horizontal: 24),
                          child: Text(
                            'No tienes reparaciones registradas en servicio técnico.',
                            textAlign: TextAlign.center,
                            style: TextStyle(color: _tenue),
                          ),
                        ),
                      ),
                    ],
                  )
                : ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: c.repairs.length,
                    itemBuilder: (_, i) => _RepairCard(
                      repair: c.repairs[i],
                      onTap: () => Navigator.of(context).push(
                        MaterialPageRoute(builder: (_) => RepairDetailView(repair: c.repairs[i])),
                      ),
                    ),
                  ),
          );
        },
      ),
    );
  }
}

class _EstadoChip extends StatelessWidget {
  final RepairModel repair;
  const _EstadoChip(this.repair);

  @override
  Widget build(BuildContext context) {
    final color = _colorEstado(repair.estado);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.18),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color),
      ),
      child: Text(repair.etiquetaEstado, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.bold)),
    );
  }
}

class _RepairCard extends StatelessWidget {
  final RepairModel repair;
  final VoidCallback onTap;
  const _RepairCard({required this.repair, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return Card(
      color: _tarjeta,
      margin: const EdgeInsets.only(bottom: 12),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: _colorEstado(repair.estado).withValues(alpha: 0.6)),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(repair.codigoorden,
                      style: const TextStyle(color: _acento, fontWeight: FontWeight.bold, fontFamily: 'monospace')),
                  _EstadoChip(repair),
                ],
              ),
              const SizedBox(height: 8),
              Text(repair.modelo ?? 'Dispositivo',
                  style: const TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
              Text('S/N: ${repair.numeroserie ?? '—'}', style: const TextStyle(color: _tenue, fontSize: 12)),
              const SizedBox(height: 6),
              Text('Ingreso: ${formatearFechaHora(repair.fechaingreso)}',
                  style: const TextStyle(color: _tenue, fontSize: 12)),
              if (repair.fechaentrega != null)
                Text('Entrega: ${formatearFechaHora(repair.fechaentrega)}',
                    style: const TextStyle(color: _tenue, fontSize: 12))
              else if (repair.fechaestimada != null)
                Text('Estimada: ${formatearFechaHora(repair.fechaestimada)}',
                    style: const TextStyle(color: _tenue, fontSize: 12)),
            ],
          ),
        ),
      ),
    );
  }
}

/// Detalle de una reparación: pasos, diagnóstico, repuestos, costo y anclaje.
class RepairDetailView extends StatelessWidget {
  final RepairModel repair;
  const RepairDetailView({super.key, required this.repair});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: _fondo,
      appBar: AppBar(
        backgroundColor: _tarjeta,
        title: Text(repair.codigoorden, style: const TextStyle(color: Colors.white, fontSize: 18)),
        iconTheme: const IconThemeData(color: _acento),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(repair.modelo ?? 'Dispositivo',
              style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.bold)),
          Text('S/N: ${repair.numeroserie ?? '—'}', style: const TextStyle(color: _tenue)),
          const SizedBox(height: 16),
          _PasosIndicator(repair: repair),
          const SizedBox(height: 16),
          _Bloque(titulo: 'Falla reportada', hijo: Text(repair.descripcionfalla, style: const TextStyle(color: Colors.white))),
          _Bloque(
            titulo: 'Diagnóstico',
            hijo: Text(
              (repair.diagnostico ?? '').isEmpty ? 'Aún sin diagnóstico.' : repair.diagnostico!,
              style: const TextStyle(color: Colors.white),
            ),
          ),
          _Bloque(
            titulo: 'Repuestos',
            hijo: repair.repuestos.isEmpty
                ? const Text('Sin repuestos registrados.', style: TextStyle(color: _tenue))
                : Column(
                    children: repair.repuestos
                        .map((r) => Padding(
                              padding: const EdgeInsets.symmetric(vertical: 2),
                              child: Row(
                                children: [
                                  Expanded(child: Text('${r.cantidad} × ${r.descripcion}', style: const TextStyle(color: Colors.white))),
                                  Text('US\$ ${r.subtotalusd.toStringAsFixed(2)}', style: const TextStyle(color: _tenue)),
                                ],
                              ),
                            ))
                        .toList(),
                  ),
          ),
          _Bloque(
            titulo: 'Costo',
            hijo: repair.cubiertagarantia
                ? const Row(children: [
                    Icon(Icons.verified_user, color: Color(0xFF34D399), size: 18),
                    SizedBox(width: 6),
                    Text('Cubierta por garantía', style: TextStyle(color: Color(0xFF34D399), fontWeight: FontWeight.bold)),
                  ])
                : Text('US\$ ${repair.costousd.toStringAsFixed(2)}',
                    style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.bold)),
          ),
          _Bloque(
            titulo: 'Fechas',
            hijo: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Ingreso: ${formatearFechaHora(repair.fechaingreso)}', style: const TextStyle(color: Colors.white)),
                Text('Estimada: ${formatearFechaHora(repair.fechaestimada)}', style: const TextStyle(color: Colors.white)),
                Text('Entrega: ${formatearFechaHora(repair.fechaentrega)}', style: const TextStyle(color: Colors.white)),
              ],
            ),
          ),
          if (repair.txhash != null)
            _Bloque(
              titulo: 'Registro en blockchain',
              hijo: Row(
                children: [
                  Expanded(
                    child: Text(abreviarHash(repair.txhash!),
                        style: const TextStyle(color: _acento, fontFamily: 'monospace')),
                  ),
                  IconButton(
                    icon: const Icon(Icons.copy, color: _tenue, size: 18),
                    tooltip: 'Copiar hash',
                    onPressed: () {
                      Clipboard.setData(ClipboardData(text: repair.txhash!));
                      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Hash copiado.')));
                    },
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

class _Bloque extends StatelessWidget {
  final String titulo;
  final Widget hijo;
  const _Bloque({required this.titulo, required this.hijo});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: _tarjeta, borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(titulo.toUpperCase(), style: const TextStyle(color: _tenue, fontSize: 11, fontWeight: FontWeight.bold)),
          const SizedBox(height: 6),
          hijo,
        ],
      ),
    );
  }
}

/// recibido → en diagnóstico → en reparación → listo → entregado.
class _PasosIndicator extends StatelessWidget {
  final RepairModel repair;
  const _PasosIndicator({required this.repair});

  @override
  Widget build(BuildContext context) {
    if (repair.estado == 'rechazado') {
      return Container(
        width: double.infinity,
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: const Color(0xFF7F1D1D).withValues(alpha: 0.5),
          borderRadius: BorderRadius.circular(12),
        ),
        child: const Text('Orden rechazada: el servicio técnico no realizó la reparación.',
            style: TextStyle(color: Color(0xFFFCA5A5))),
      );
    }
    final actual = repair.pasoActual;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: _tarjeta, borderRadius: BorderRadius.circular(12)),
      child: Column(
        children: [
          for (var i = 0; i < RepairModel.pasos.length; i++)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Row(
                children: [
                  Icon(
                    i < actual ? Icons.check_circle : (i == actual ? Icons.radio_button_checked : Icons.radio_button_unchecked),
                    color: i <= actual ? _colorEstado(RepairModel.pasos[i]) : _tenue,
                    size: 20,
                  ),
                  const SizedBox(width: 10),
                  Text(
                    RepairModel.etiquetas[RepairModel.pasos[i]]!,
                    style: TextStyle(
                      color: i <= actual ? Colors.white : _tenue,
                      fontWeight: i == actual ? FontWeight.bold : FontWeight.normal,
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
