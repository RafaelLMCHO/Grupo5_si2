import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:share_plus/share_plus.dart';
import '../controllers/transfer_controller.dart';
import '../models/repair_model.dart' show formatearFechaHora;
import '../models/transfer_model.dart';

const _fondo = Color(0xFF0F172A);
const _tarjeta = Color(0xFF1E293B);
const _acento = Color(0xFF38BDF8);
const _tenue = Color(0xFF94A3B8);

Color _colorEstado(String estado) {
  switch (estado) {
    case 'pendiente':
      return const Color(0xFFFBBF24);
    case 'aceptada':
      return const Color(0xFF34D399);
    case 'vencida':
      return const Color(0xFFF87171);
    default:
      return const Color(0xFF94A3B8); // rechazada / cancelada
  }
}

/// CU-043: transferir mi dispositivo (pestaña "Mis transferencias") y recibir uno con código ("Recibir").
class TransfersView extends StatefulWidget {
  final TransferController controller;

  const TransfersView({super.key, required this.controller});

  @override
  State<TransfersView> createState() => _TransfersViewState();
}

class _TransfersViewState extends State<TransfersView> {
  @override
  void initState() {
    super.initState();
    widget.controller.load();
  }

  @override
  Widget build(BuildContext context) {
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        backgroundColor: _fondo,
        appBar: AppBar(
          backgroundColor: _tarjeta,
          title: const Text('Transferir mi dispositivo (CU-043)', style: TextStyle(color: Colors.white, fontSize: 18)),
          iconTheme: const IconThemeData(color: _acento),
          bottom: const TabBar(
            labelColor: _acento,
            unselectedLabelColor: _tenue,
            indicatorColor: _acento,
            tabs: [Tab(text: 'Mis transferencias'), Tab(text: 'Recibir')],
          ),
          actions: [
            IconButton(
              icon: const Icon(Icons.refresh, color: _acento),
              tooltip: 'Actualizar',
              onPressed: () => widget.controller.load(),
            ),
          ],
        ),
        body: TabBarView(
          children: [
            _MisTransferenciasTab(controller: widget.controller),
            _RecibirTab(controller: widget.controller),
          ],
        ),
      ),
    );
  }
}

void _aviso(BuildContext context, String texto, {bool error = false}) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    content: Text(texto),
    backgroundColor: error ? const Color(0xFF991B1B) : const Color(0xFF065F46),
  ));
}

// ------------------------------------------------------------------ Mis transferencias
class _MisTransferenciasTab extends StatelessWidget {
  final TransferController controller;
  const _MisTransferenciasTab({required this.controller});

  Future<void> _iniciar(BuildContext context) async {
    final disponibles = controller.devices.where((d) => !d.transferenciaPendiente).toList();
    if (disponibles.isEmpty) {
      _aviso(context, 'No tienes dispositivos disponibles para transferir.', error: true);
      return;
    }
    final elegido = await showModalBottomSheet<OwnedDeviceModel>(
      context: context,
      backgroundColor: _tarjeta,
      builder: (ctx) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text('Elige el dispositivo a transferir',
                  style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
            ),
            ...disponibles.map((d) => ListTile(
                  leading: const Icon(Icons.phone_iphone, color: _acento),
                  title: Text(d.modelo ?? 'Dispositivo', style: const TextStyle(color: Colors.white)),
                  subtitle: Text('S/N: ${d.numeroserie}', style: const TextStyle(color: _tenue)),
                  onTap: () => Navigator.of(ctx).pop(d),
                )),
          ],
        ),
      ),
    );
    if (elegido == null || !context.mounted) return;

    final t = await controller.create(elegido.idunidad);
    if (!context.mounted) return;
    if (t == null) {
      _aviso(context, controller.actionError ?? 'No se pudo crear la transferencia.', error: true);
      return;
    }
    await _mostrarCodigo(context, t);
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (context, _) {
        if (controller.isLoading && controller.transfers.isEmpty) {
          return const Center(child: CircularProgressIndicator(color: _acento));
        }
        if (controller.errorMessage != null) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.error_outline, color: Color(0xFFF87171), size: 48),
                  const SizedBox(height: 12),
                  Text(controller.errorMessage!, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFFFCA5A5))),
                  const SizedBox(height: 16),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7)),
                    onPressed: () => controller.load(),
                    child: const Text('Reintentar', style: TextStyle(color: Colors.white)),
                  ),
                ],
              ),
            ),
          );
        }
        return Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
              child: SizedBox(
                width: double.infinity,
                child: ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF0284C7),
                    padding: const EdgeInsets.symmetric(vertical: 14),
                  ),
                  icon: const Icon(Icons.swap_horiz, color: Colors.white),
                  label: const Text('Transferir un dispositivo', style: TextStyle(color: Colors.white)),
                  onPressed: controller.isWorking ? null : () => _iniciar(context),
                ),
              ),
            ),
            Expanded(
              child: RefreshIndicator(
                color: _acento,
                onRefresh: () => controller.load(),
                child: controller.transfers.isEmpty
                    ? ListView(
                        children: const [
                          SizedBox(height: 80),
                          Center(
                            child: Padding(
                              padding: EdgeInsets.symmetric(horizontal: 24),
                              child: Text('Aún no tienes transferencias.', style: TextStyle(color: _tenue)),
                            ),
                          ),
                        ],
                      )
                    : ListView.builder(
                        padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                        itemCount: controller.transfers.length,
                        itemBuilder: (ctx, i) => _TransferCard(controller: controller, transfer: controller.transfers[i]),
                      ),
              ),
            ),
          ],
        );
      },
    );
  }
}

Future<void> _mostrarCodigo(BuildContext context, TransferModel t) {
  final codigo = t.codigo ?? '';
  return showDialog<void>(
    context: context,
    builder: (ctx) => AlertDialog(
      backgroundColor: _tarjeta,
      title: const Text('Transferencia creada', style: TextStyle(color: Colors.white)),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text('Entrega este código a quien recibirá ${t.modelo ?? 'el dispositivo'}:',
              textAlign: TextAlign.center, style: const TextStyle(color: _tenue)),
          const SizedBox(height: 16),
          SelectableText(codigo,
              style: const TextStyle(color: _acento, fontSize: 30, fontWeight: FontWeight.bold, letterSpacing: 4, fontFamily: 'monospace')),
          const SizedBox(height: 12),
          Text('Vence el ${formatearFechaHora(t.fechavencimiento)}. Es de un solo uso.',
              textAlign: TextAlign.center, style: const TextStyle(color: _tenue, fontSize: 12)),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () {
            Clipboard.setData(ClipboardData(text: codigo));
            ScaffoldMessenger.of(ctx).showSnackBar(const SnackBar(content: Text('Código copiado.')));
          },
          child: const Text('Copiar'),
        ),
        TextButton(
          onPressed: () => Share.share(
            'Código de transferencia de tu dispositivo: $codigo (vence el ${formatearFechaHora(t.fechavencimiento)}).',
          ),
          child: const Text('Compartir'),
        ),
        TextButton(onPressed: () => Navigator.of(ctx).pop(), child: const Text('Cerrar')),
      ],
    ),
  );
}

class _TransferCard extends StatelessWidget {
  final TransferController controller;
  final TransferModel transfer;
  const _TransferCard({required this.controller, required this.transfer});

  Future<void> _cancelar(BuildContext context) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: _tarjeta,
        title: const Text('¿Cancelar la transferencia?', style: TextStyle(color: Colors.white)),
        content: const Text('El código dejará de servir.', style: TextStyle(color: _tenue)),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Volver')),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Cancelar transferencia')),
        ],
      ),
    );
    if (ok != true || !context.mounted) return;
    final r = await controller.cancel(transfer.idtransferencia);
    if (!context.mounted) return;
    _aviso(context, r != null ? 'Transferencia cancelada.' : (controller.actionError ?? 'No se pudo cancelar.'),
        error: r == null);
  }

  @override
  Widget build(BuildContext context) {
    final t = transfer;
    final color = _colorEstado(t.estado);
    return Card(
      color: _tarjeta,
      margin: const EdgeInsets.only(bottom: 12),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: color.withValues(alpha: 0.6)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Text(t.modelo ?? 'Dispositivo',
                      style: const TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: color.withValues(alpha: 0.18),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: color),
                  ),
                  child: Text(t.etiquetaEstado, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.bold)),
                ),
              ],
            ),
            Text('S/N: ${t.numeroserie ?? '—'}', style: const TextStyle(color: _tenue, fontSize: 12)),
            const SizedBox(height: 6),
            if (t.cedentenombre != null)
              Text('De: ${t.cedentenombre}', style: const TextStyle(color: _tenue, fontSize: 12)),
            if (t.receptornombre != null)
              Text('Para: ${t.receptornombre}', style: const TextStyle(color: _tenue, fontSize: 12)),
            Text('Solicitada: ${formatearFechaHora(t.fechasolicitud)}', style: const TextStyle(color: _tenue, fontSize: 12)),
            Text(
              t.esPendiente
                  ? 'Vence: ${formatearFechaHora(t.fechavencimiento)}'
                  : 'Respuesta: ${formatearFechaHora(t.fecharespuesta)}',
              style: const TextStyle(color: _tenue, fontSize: 12),
            ),
            if (t.esPendiente && t.codigo != null) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: Text(t.codigo!,
                        style: const TextStyle(color: _acento, fontSize: 20, fontWeight: FontWeight.bold, letterSpacing: 3, fontFamily: 'monospace')),
                  ),
                  IconButton(
                    icon: const Icon(Icons.share, color: _acento),
                    tooltip: 'Compartir código',
                    onPressed: () => Share.share(
                      'Código de transferencia de tu dispositivo: ${t.codigo} (vence el ${formatearFechaHora(t.fechavencimiento)}).',
                    ),
                  ),
                  TextButton(
                    onPressed: controller.isWorking ? null : () => _cancelar(context),
                    child: const Text('Cancelar', style: TextStyle(color: Color(0xFFF87171))),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

// ------------------------------------------------------------------ Recibir
class _RecibirTab extends StatefulWidget {
  final TransferController controller;
  const _RecibirTab({required this.controller});

  @override
  State<_RecibirTab> createState() => _RecibirTabState();
}

class _RecibirTabState extends State<_RecibirTab> {
  final _codigoCtrl = TextEditingController();
  TransferPreviewModel? _preview;
  String? _error;
  String? _exito;

  @override
  void dispose() {
    _codigoCtrl.dispose();
    super.dispose();
  }

  Future<void> _consultar() async {
    final codigo = _codigoCtrl.text.trim();
    if (codigo.length < 8) {
      setState(() {
        _error = 'Ingresa el código completo (8 a 12 caracteres).';
        _preview = null;
        _exito = null;
      });
      return;
    }
    final p = await widget.controller.preview(codigo);
    if (!mounted) return;
    setState(() {
      _preview = p;
      _error = p == null ? widget.controller.actionError : null;
      _exito = null;
    });
  }

  Future<void> _aceptar() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: _tarjeta,
        title: const Text('¿Aceptar la transferencia?', style: TextStyle(color: Colors.white)),
        content: Text(
          'El dispositivo ${_preview?.modelo ?? ''} (S/N ${_preview?.numeroserie ?? '—'}) pasará a ser tuyo.',
          style: const TextStyle(color: _tenue),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Volver')),
          TextButton(onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Aceptar')),
        ],
      ),
    );
    if (ok != true) return;
    final t = await widget.controller.accept(_codigoCtrl.text);
    if (!mounted) return;
    setState(() {
      if (t != null) {
        _exito = '¡Listo! ${t.modelo ?? 'El dispositivo'} (S/N ${t.numeroserie ?? '—'}) ahora es tuyo.';
        _error = null;
        _preview = null;
        _codigoCtrl.clear();
      } else {
        _error = widget.controller.actionError;
      }
    });
  }

  Future<void> _rechazar() async {
    final p = _preview;
    if (p == null) return;
    final t = await widget.controller.reject(p.idtransferencia);
    if (!mounted) return;
    setState(() {
      if (t != null) {
        _exito = 'Rechazaste la transferencia.';
        _error = null;
        _preview = null;
        _codigoCtrl.clear();
      } else {
        _error = widget.controller.actionError;
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.controller,
      builder: (context, _) {
        final trabajando = widget.controller.isWorking;
        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            const Text('Ingresa el código que te entregó el propietario del dispositivo.',
                style: TextStyle(color: _tenue)),
            const SizedBox(height: 12),
            TextField(
              controller: _codigoCtrl,
              textCapitalization: TextCapitalization.characters,
              maxLength: 12,
              style: const TextStyle(color: Colors.white, fontSize: 22, letterSpacing: 3, fontFamily: 'monospace'),
              decoration: InputDecoration(
                counterText: '',
                hintText: 'CÓDIGO',
                hintStyle: const TextStyle(color: _tenue),
                filled: true,
                fillColor: _tarjeta,
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
              ),
              onSubmitted: (_) => _consultar(),
            ),
            const SizedBox(height: 12),
            ElevatedButton(
              style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFF0284C7),
                padding: const EdgeInsets.symmetric(vertical: 14),
              ),
              onPressed: trabajando ? null : _consultar,
              child: trabajando
                  ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : const Text('Verificar código', style: TextStyle(color: Colors.white)),
            ),
            if (_error != null)
              Container(
                margin: const EdgeInsets.only(top: 16),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(color: const Color(0xFF7F1D1D).withValues(alpha: 0.6), borderRadius: BorderRadius.circular(10)),
                child: Text(_error!, style: const TextStyle(color: Color(0xFFFCA5A5))),
              ),
            if (_exito != null)
              Container(
                margin: const EdgeInsets.only(top: 16),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(color: const Color(0xFF064E3B).withValues(alpha: 0.8), borderRadius: BorderRadius.circular(10)),
                child: Text(_exito!, style: const TextStyle(color: Color(0xFF6EE7B7))),
              ),
            if (_preview != null) ...[
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(color: _tarjeta, borderRadius: BorderRadius.circular(14), border: Border.all(color: _acento)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(_preview!.modelo ?? 'Dispositivo',
                        style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.bold)),
                    Text('S/N: ${_preview!.numeroserie ?? '—'}', style: const TextStyle(color: _tenue)),
                    if (_preview!.cedentenombre != null)
                      Text('Propietario actual: ${_preview!.cedentenombre}', style: const TextStyle(color: _tenue)),
                    Text('Estado: ${TransferModel.etiquetas[_preview!.estado] ?? _preview!.estado}',
                        style: TextStyle(color: _colorEstado(_preview!.estado), fontWeight: FontWeight.bold)),
                    Text('Vence: ${formatearFechaHora(_preview!.fechavencimiento)}', style: const TextStyle(color: _tenue)),
                    if (_preview!.estado == 'pendiente') ...[
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: ElevatedButton(
                              style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF059669)),
                              onPressed: trabajando ? null : _aceptar,
                              child: const Text('Aceptar', style: TextStyle(color: Colors.white)),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: OutlinedButton(
                              onPressed: trabajando ? null : _rechazar,
                              child: const Text('Rechazar', style: TextStyle(color: Color(0xFFF87171))),
                            ),
                          ),
                        ],
                      ),
                    ] else
                      const Padding(
                        padding: EdgeInsets.only(top: 10),
                        child: Text('Esta transferencia ya no se puede aceptar.', style: TextStyle(color: Color(0xFFFCA5A5))),
                      ),
                  ],
                ),
              ),
            ],
          ],
        );
      },
    );
  }
}
