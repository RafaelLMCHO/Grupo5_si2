import { Component, DestroyRef, EventEmitter, Input, Output, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, of } from 'rxjs';
import { catchError, debounceTime, distinctUntilChanged, switchMap } from 'rxjs/operators';
import { UnitService } from '../services/unit.service';
import { UnitItem } from '../../models/auth.models';

@Component({
  selector: 'app-unit-autocomplete',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: '../../views/shared/unit-autocomplete.view.html'
})
export class UnitAutocompleteController {
  private unitService = inject(UnitService);
  private destroyRef = inject(DestroyRef);
  private search$ = new Subject<string>();

  private _selectedId: number | null = null;

  @Input() set selectedUnitId(value: number | null | undefined) {
    const normalized = value ? Number(value) : null;
    if (normalized === this._selectedId) return;
    this._selectedId = normalized;
    if (!normalized) {
      this.selectedLabel.set('');
      this.searchText.set('');
      return;
    }
    const local = this.options().find(u => u.idunidad === normalized);
    if (local) {
      this.applySelectedLabel(local);
    } else {
      this.unitService.searchUnits('', 1, normalized).subscribe({
        next: (res) => {
          if (res.items.length > 0) {
            this.applySelectedLabel(res.items[0]);
          } else {
            this.selectedLabel.set(`Unidad #${normalized}`);
            this.searchText.set(`Unidad #${normalized}`);
          }
        },
        error: () => {
          this.selectedLabel.set(`Unidad #${normalized}`);
          this.searchText.set(`Unidad #${normalized}`);
        }
      });
    }
  }
  get selectedUnitId(): number | null {
    return this._selectedId;
  }

  @Input() placeholder: string = 'Buscar unidad por S/N o IMEI...';
  @Input() emptyLabel: string = 'Todas las unidades';
  @Input() allowClear: boolean = true;

  @Output() unitSelected = new EventEmitter<number | null>();

  searchText = signal<string>('');
  selectedLabel = signal<string>('');
  options = signal<UnitItem[]>([]);
  totalMatches = signal<number>(0);
  isLoading = signal<boolean>(false);
  isOpen = signal<boolean>(false);

  constructor() {
    this.search$
      .pipe(
        debounceTime(250),
        distinctUntilChanged(),
        switchMap((term) => {
          this.isLoading.set(true);
          return this.unitService.searchUnits(term, 20).pipe(
            catchError(() => of({ total: 0, items: [] }))
          );
        }),
        takeUntilDestroyed(this.destroyRef)
      )
      .subscribe((res) => {
        this.options.set(res.items);
        this.totalMatches.set(res.total);
        this.isLoading.set(false);
      });
  }

  private applySelectedLabel(u: UnitItem): void {
    const label = u.variante?.sku ? `${u.numeroserie} (${u.variante.sku})` : u.numeroserie;
    this.selectedLabel.set(label);
    this.searchText.set(label);
  }

  onFocus(): void {
    this.isOpen.set(true);
    if (this._selectedId && this.searchText() === this.selectedLabel()) {
      this.searchText.set('');
      this.search$.next('');
    } else if (this.options().length === 0) {
      this.search$.next(this.searchText());
    }
  }

  onInputChange(value: string): void {
    this.searchText.set(value);
    this.isOpen.set(true);
    this.search$.next(value);
  }

  selectUnit(u: UnitItem): void {
    this._selectedId = u.idunidad;
    this.applySelectedLabel(u);
    this.isOpen.set(false);
    this.unitSelected.emit(u.idunidad);
  }

  clearSelection(): void {
    this._selectedId = null;
    this.selectedLabel.set('');
    this.searchText.set('');
    this.isOpen.set(false);
    this.unitSelected.emit(null);
  }

  onBlur(): void {
    setTimeout(() => {
      this.isOpen.set(false);
      if (this._selectedId && !this.searchText().trim()) {
        this.searchText.set(this.selectedLabel());
      }
    }, 150);
  }
}
