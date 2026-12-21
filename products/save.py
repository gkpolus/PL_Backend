@method_decorator(csrf_exempt, name='dispatch')
class CopyProductCreateAPIView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            print(request.data)
            product_id = request.data.get('id')  # Для обновления существующего продукта
            is_update = product_id is not None

            is_copy = not is_update and 'copyitem' in request.data and 'old_item_id' in request.data

            # Получаем или создаем продукт
            if is_update:
                try:
                    product = Product.objects.get(id=product_id)
                    print(f'продукт получен {product}')
                except Product.DoesNotExist:
                    print(f'продукт не найден')
                    return Response({'success': False, 'error': 'Product not found'}, status=404)
            else:
                product = Product()
                product.save()

                print(f'продукт создан')

                # Копирование файлов из старого товара
                if is_copy:
                    old_product_id = request.data.get('old_item_id')
                    try:
                        old_product = Product.objects.get(id=old_product_id)

                        # 1. Копируем основное изображение (если нужно)
                        if old_product.image:
                            product.image = old_product.image
                            product.save()
                            print(f'Скопировано основное изображение')

                        # 3. Копируем изображения галереи (1 SQL запрос на изображение)
                        old_images = old_product.images.all()
                        for img in old_images:
                            ProductImage.objects.create(
                                product=product,
                                image=img.image,
                                # Копируем дополнительные поля если есть:
                                # order=img.order,
                                # is_main=img.is_main,
                            )

                        # 3. Копируем атрибуты (если нужно)
                        old_attributes = ProductDynamicAttributeValue.objects.filter(product_id=old_product_id)
                        for old_attr in old_attributes:
                            ProductDynamicAttributeValue.objects.create(
                                product=product,
                                dynamic_parameter=old_attr.dynamic_parameter,
                                dynamic_attribute=old_attr.dynamic_attribute,
                                image=old_attr.image  # Та же самая ссылка на файл
                            )
                        print(f'Скопировано {old_attributes.count()} атрибутов')

                    except Product.DoesNotExist:
                        print('Старый продукт не найден, копирование невозможно')
                else:
                    pass

            # Обновляем основные поля
            product.name = request.data.get('name', product.name)
            print(f'успешно обновлено {product.name}')
            product.article = request.data.get('article', product.article)
            print(f'успешно обновлено {product.article}')
            product.slug = request.data.get('slug', product.slug)
            print(f'успешно обновлено {product.slug}')
            product.price = float(request.data.get('price', product.price or 0))
            print(f'успешно обновлено {product.price}')
            product.content = request.data.get('content', product.content)
            print(f'успешно обновлено {product.content}')
            product.seo_title = request.data.get('seo_title', product.seo_title)
            print(f'успешно обновлено {product.seo_title}')
            product.seo_description = request.data.get('seo_description', product.seo_description)
            print(f'успешно обновлено {product.seo_description}')
            product.seo_keywords = request.data.get('seo_keywords', product.seo_keywords)
            print(f'успешно обновлено {product.seo_keywords}')
            product.seo_tags = request.data.get('seo_tags', product.seo_tags)
            print(f'успешно обновлено {product.seo_tags}')
            print(f'save_image')
            if 'product_groups_value' in request.data:
                group = ProductGroup.objects.get(article=request.data.get('product_groups_value'))
                print(f'Группа найдена: {group}')
                product.group = group
                print(f'Группа присвоена: {product.group}')

            # Сохраняем продукт перед созданием атрибута
            product.save()
            print(f'Продукт сохранен с ID: {product.id}')
            print(f"печатаю переменную {request.data.get('save_image')}")

            # Создаем или обновляем атрибут продукта
            if 'save_image' in request.data:
                attribute_data = {
                    'product': product,
                }
                print(f'save_image')
            else:
                attribute_data = {
                    'product': product,
                    'image': request.FILES.get('attribute_image')
                }
                print(f'no save_image')

            # Получаем параметр и значение, если они указаны
            if 'attribute_value' in request.data:
                try:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    attribute_data['dynamic_parameter'] = value
                except DynemicParametrType.DoesNotExist:
                    return Response({'success': False, 'error': 'DynemicParametrType not found'}, status=400)

            # Создаем или обновляем атрибут
            if is_update:
                product_attribute, created = ProductDynamicAttributeValue.objects.get_or_create(product=product)

                if 'attribute_value' in request.data:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    product_attribute.dynamic_parameter = value
                if 'attribute_name' in request.data:
                    name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                    product_attribute.dynamic_attribute = name

                if 'save_image' in request.data:
                    pass
                else:
                    product_attribute.image = request.FILES.get('attribute_image')
                product_attribute.save()

            else:
                product_attribute, created = ProductDynamicAttributeValue.objects.get_or_create(product=product)

                if 'attribute_value' in request.data:
                    value = DynemicParametrType.objects.get(name=str(request.data.get('attribute_value')))
                    product_attribute.dynamic_parameter = value
                if 'attribute_name' in request.data:
                    name = DynamicParameter.objects.get(name=str(request.data.get('attribute_name')))
                    product_attribute.dynamic_attribute = name

                if 'save_image' in request.data:
                    pass
                else:
                    product_attribute.image = request.FILES.get('attribute_image')
                product_attribute.save()


            # Обработка ForeignKey полей
            if 'manufacturer' in request.data:
                manufacturer_id = int(request.data.get('manufacturer', 0))
                try:
                    product.manufacturer = Manufacturer.objects.get(id=manufacturer_id)
                    print(f'product.manufacturer: {product.manufacturer}')
                except Manufacturer.DoesNotExist:
                    return Response({'success': False, 'error': 'Manufacturer not found'}, status=400)

            if 'brand' in request.data:
                brand_id = int(request.data.get('brand', 0))
                try:
                    product.brand = Brand.objects.get(id=brand_id)
                    print(f'product.brand: {product.brand}')
                except Brand.DoesNotExist:
                    return Response({'success': False, 'error': 'Brand not found'}, status=400)

            # Обновляем основное изображение
            if 'image' in request.FILES:
                product.image = request.FILES['image']
                print(f'product.image: {product.image}')

            product.save()
            print(f'product.save(): product.save()')

            # 1. Получаем список переданных ID существующих изображений
            existing_images_ids = []
            for key in request.data:
                if key.startswith('existing_images['):
                    existing_images_ids.append(int(request.data[key]))



            if is_copy:
                pass
            else:
                # 2. Удаляем изображения, которые есть у товара, но не пришли в запросе
                ProductImage.objects.filter(product=product).exclude(id__in=existing_images_ids).delete()

                # 3. Добавляем новые изображения (только если они еще не были сохранены)
                if hasattr(request, 'FILES'):
                    for key, file in request.FILES.items():
                        if key.startswith('new_images['):
                            # Проверяем, не было ли это изображение уже сохранено
                            if not ProductImage.objects.filter(product=product, image__endswith=file.name).exists():
                                ProductImage.objects.create(product=product, image=file)

                # Обновление ManyToMany связей
            if 'subcategory' in request.data:
                subcategory_ids = [int(id) for id in request.data.getlist('subcategory') if str(id).isdigit()]
                product.subcategory.set(subcategory_ids)

            if 'category' in request.data:
                category_ids = [int(id) for id in request.data.getlist('category') if str(id).isdigit()]
                product.category.set(category_ids)

            if 'tags' in request.data:
                tags_ids = [int(id) for id in request.data.getlist('tags') if id.isdigit()]
                product.tags.set(tags_ids)


            # Обновление ценовых параметров
            price_fields = {
                'price_m2': 'м2',
                'price_m3': 'м3',
                'price_kg': 'кг',
                'price_li': 'л'
            }
            for field, name in price_fields.items():
                if field in request.data:
                    ProductPrices.objects.update_or_create(
                        name=name,
                        product=product,
                        defaults={'price': float(request.data.get(field, 0))}
                    )

            # Обновление динамических параметров
            if 'dynamic_parameters' in request.data:
                try:
                    # Сначала удаляем старые параметры при обновлении
                    if is_update:
                        ProductDynamicParameterValue.objects.filter(product=product).delete()

                    params_data = json.loads(request.data['dynamic_parameters']) if isinstance(
                        request.data['dynamic_parameters'], str) else request.data['dynamic_parameters']
                    for param in params_data:
                        characteristic, _ = DynamicParameter.objects.get_or_create(
                            name=param.get('characteristic', '').strip()
                        )

                        type_obj = None
                        if param.get('type'):
                            type_obj, _ = DynemicParametrType.objects.get_or_create(
                                name=param.get('type').strip()
                            )

                        ProductDynamicParameterValue.objects.create(
                            product=product,
                            dynamic_parameter=characteristic,
                            value=str(param.get('value', '')),
                            type=type_obj
                        )
                except Exception as e:
                    print(f"Ошибка обработки dynamic_parameters: {e}")

            return Response({
                'success': True,
                'product_id': product.id,
                'action': 'updated' if is_update else 'created'
            }, status=200 if is_update else 201)

        except Exception as e:
            print('Ошибка при сохранении продукта:', str(e))
            return Response({'success': False, 'error': str(e)}, status=400)
