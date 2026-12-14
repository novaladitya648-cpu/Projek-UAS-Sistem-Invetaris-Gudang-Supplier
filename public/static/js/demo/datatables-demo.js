// Aktifkan DataTables pada semua tabel ber-class "datatable"
$(document).ready(function () {
  $('.datatable').DataTable({
    "pageLength": 5,
    "lengthMenu": [5, 10, 25],
    "language": {
      "lengthMenu": "Tampilkan _MENU_ data",
      "zeroRecords": "Data tidak ditemukan",
      "info": "Menampilkan halaman _PAGE_ dari _PAGES_",
      "infoEmpty": "Tidak ada data",
      "infoFiltered": "(difilter dari _MAX_ total data)",
      "search": "Cari:",
      "paginate": {
        "first": "Pertama",
        "last": "Terakhir",
        "next": "Next",
        "previous": "Previous"
      }
    }
  });
});
