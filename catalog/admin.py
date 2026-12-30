# from django.contrib import admin
# from unfold.admin import ModelAdmin, TabularInline
#
# from products.models import Subcategory, Category, Tag, CatalogFilter
#
#
# class SubcategoryAdmin(ModelAdmin):
#     list_display = ('name',)
#     search_fields = ('name',)
#     prepopulated_fields = {'slug': ('name', ), }
# class SubcategoryInline(TabularInline):
#     model = Subcategory
#     extra = 1
# class CategoryAdmin(ModelAdmin):
#     inlines = [SubcategoryInline]
#     list_display = ('name', 'created_at', 'updated_at')
#     search_fields = ('name',)
#     prepopulated_fields = {'slug': ('name', ), }
# class TagAdmin(ModelAdmin):
#     list_display = ('name',)
#     search_fields = ('name',)
#
# class AdminCatalogFilter(ModelAdmin):
#     list_display = ('name', )
#     search_fields = ('name', )
#
# admin.site.register(Category, CategoryAdmin)
# admin.site.register(Subcategory, SubcategoryAdmin)
# admin.site.register(Tag, TagAdmin)
# admin.site.register(CatalogFilter, AdminCatalogFilter)