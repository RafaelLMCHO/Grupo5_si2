import { Component, EventEmitter, Input, Output, computed, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

@Component({
  selector: 'app-pagination-bar',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: '../../views/shared/pagination-bar.view.html'
})
export class PaginationBarController {
  private _total = signal<number>(0);
  private _currentPage = signal<number>(1);
  private _pageSize = signal<number>(20);

  @Input() set total(v: number) {
    this._total.set(Number(v) || 0);
  }
  get total(): number {
    return this._total();
  }

  @Input() set currentPage(v: number) {
    this._currentPage.set(Math.max(1, Number(v) || 1));
  }
  get currentPage(): number {
    return this._currentPage();
  }

  @Input() set pageSize(v: number) {
    this._pageSize.set(Math.max(1, Number(v) || 20));
  }
  get pageSize(): number {
    return this._pageSize();
  }

  @Input() itemLabel: string = 'registros';

  @Output() pageChange = new EventEmitter<number>();
  @Output() pageSizeChange = new EventEmitter<number>();

  totalPages = computed(() => Math.ceil(this._total() / this._pageSize()) || 1);
  startIndex = computed(() => {
    const t = this._total();
    return t === 0 ? 0 : (this._currentPage() - 1) * this._pageSize() + 1;
  });
  endIndex = computed(() => Math.min(this._currentPage() * this._pageSize(), this._total()));

  prevPage(): void {
    if (this._currentPage() > 1) {
      this.pageChange.emit(this._currentPage() - 1);
    }
  }

  nextPage(): void {
    if (this._currentPage() < this.totalPages()) {
      this.pageChange.emit(this._currentPage() + 1);
    }
  }

  onSizeChange(newSize: number): void {
    this.pageSizeChange.emit(Number(newSize) || 20);
  }
}
