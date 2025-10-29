from collections import OrderedDict
import requests
from fake_useragent import UserAgent
import time
import calendar
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta



def generic_headers():
    """Создает стандартные заголовки для HTTP-запросов с случайным User-Agent"""
    user_agent = UserAgent().random
    headers = {
        'User-Agent': f"{user_agent}",
        'Content-Type': 'application/json'
    }
    return headers



class TaskLinks:
    def __init__(self, links):
        self.links = links
    def __repr__(self):
        return f"TaskLinks({self.links})"
    def __call__(self) -> list[str]:
        return self.links
    def __str__(self):
        return "\n".join(self.links)
    
    def tests(self) -> list[str]:
        """Получить из ссылок, только ссылки на тесты"""
        return [link for link in self.links if "naurok.com.ua/test" in link or "miyklas" in link or "vseosvi" in link or "wordwall" in link or  "forms.gle" in link]
    def naurok(self) -> list[str]:
        """Получить из ссылок, только ссылки на тесты Naurok"""
        return [link for link in self.links if "naurok.com.ua/test" in link]
    def miyklass(self) -> list[str]:
        """Получить из ссылок, только ссылки на тесты MiyKlass"""
        return [link for link in self.links if "miyklas" in link]
    def vseosvita(self) -> list[str]:
        """Получить из ссылок, только ссылки на тесты VseOsvita"""
        return [link for link in self.links if "vseosvita" in link]




class Human:
    def __init__(self, email: str, password: str) -> None:
        payload = {
            'email': email,
            'password': password
        }
        params = {
            "expand": "user,userTariff.tariffPlan,page=1",
            "_limit": "30"
        }
        self.email = email
        self.session = requests.Session()
        self.session.headers.update(generic_headers())
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=100,
            pool_maxsize=100,
            max_retries=3,
            pool_block=False
        )
        self.session.mount('https://', adapter)
        self.session.mount('http://', adapter)
        self.cookies = self.session.post('https://api.human.ua/v1/auth',  json=payload).cookies
        response = self.session.get('https://api.human.ua/v1/user/institutions', 
                                    
                                    cookies=self.cookies,
                                    params=params).json()
        try:
            self.human_id = response["institutions"][0]['id']
        except KeyError:
            raise KeyError("Неверно указаны данные для входа!")
        self.name = response['institutions'][0]['first_name']
        print("""ᴍᴀᴅᴇ ʙʏ ғᴇʀʏᴜᴠᴠᴀ""")
    
    def __str__(self):
        return f"My name: {self.name}\nMy email: {self.email}\nMy human_id: {self.human_id}\nMy requests headers: {self.headers}"

    def get_tasks(self) -> list:
        """Получить все заданные задания"""
        result = []
        params = {
            "expand": "type.name,group.subject,home_tasks_user.assessment",
            "filter": "received",
        }
        response = self.session.get(f'https://api.human.ua/v1/{self.human_id}/home-task/home-task/students-tasks', 
                                 
                                cookies=self.cookies,
                                params=params )
        for i in response.json():
            result.append(i)
        return result
    
    def get_this_weeks_lessons(self) -> list[dict]:
        """Получает расписание всех уроков на текущую неделю.

        Returns:
            list[dict]: Список уроков с информацией:
                - предмет
                - время проведения
                - ссылка на онлайн-конференцию (если есть)
                - кабинет
                
        Raises:
            requests.RequestException: При ошибке запроса к API
            KeyError: При некорректном формате ответа от API
        """
        try:
            # Вычисляем временные границы текущей недели
            today = datetime.today()
            start_of_week = today - timedelta(days=today.weekday())
            start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)
            end_of_week = start_of_week + timedelta(days=6, hours=23, minutes=59, seconds=59)

            params = {
                "dateStart": int(start_of_week.timestamp()),
                "dateFinish": int(end_of_week.timestamp()),
                "expand": "group.subject,webConference,classroom",
            }

            response = self.session.get(
                f'https://api.human.ua/v1/{self.human_id}/calendar',
                cookies=self.cookies,
                params=params,
                timeout=10  # Добавляем таймаут
            )
            response.raise_for_status()  # Проверяем статус ответа
            
            data = response.json()
            return data.get('lessonEvents', [])  # Безопасное получение списка уроков

        except requests.RequestException as e:
            print(f"Error fetching lessons: {e}")
            return []
        except (KeyError, ValueError) as e:
            print(f"Error parsing response: {e}")
            return []
    
    def get_nearest_lesson(self) -> list[dict, str]:
        """Получает информацию о ближайшем уроке в расписании, включая время начала и детали урока"""
        now = datetime.now()
        start_of_day = datetime(year=now.year, month=now.month, day=now.day).timestamp()
        dates = []
        lessons = []

        while True:
            params = {
                "dateStart": start_of_day,
                "dateFinish": start_of_day+86400,
                "expand": "group.subject,webConference,classroom"
            }
            response = self.session.get(f'https://api.human.ua/v1/{self.human_id}/calendar', 
                                     
                                    cookies=self.cookies,
                                    params=params)
            for i in response.json()['lessonEvents']:
                if i['date'] > round(time.time()):
                    dates.append(i['date'])
                    lessons.append(i)
            if dates:
                nearest_date = min(dates, key=lambda x: abs(x - round(time.time())))
                position = dates.index(nearest_date)
                try:
                    return [lessons[position], lessons[position]['webConference']['url']][0]
                except:
                    return [lessons[position], None][0]
            
            start_of_day += 86400
    
    def get_all_tasks_links(self) -> list[str]:
        """Получает все ссылки из всех когда-либо заданных домашних заданий.
        Включает ссылки на тесты, документы и другие учебные материалы.
        
        Возвращает список URL-адресов"""
        urls = []
        result = []
        def get_links(url) -> None:
            try:
                for task in url['lesson_tasks']:
                    if 'content' in task and 'blocks' in task['content']:
                        for block in task['content']['blocks']:
                            if 'link' in block['data']:
                                link = block['data']['link'].get('url')
                                if link:
                                    result.append(link)
            except:
                try:
                    for task in url['home_tasks']:
                        if 'content' in task and 'blocks' in task['content']:
                            for block in task['content']['blocks']:
                                if 'link' in block['data']:
                                    link = block['data']['link'].get('url')
                                    if link:
                                        result.append(link)
                except:
                    pass
        
        def get_task(url) -> None:
            params = {
                "expand": "members,home_tasks.assessments,home_tasks.recipients,home_tasks.type,home_tasks.home_tasks_users,home_tasks.files,home_tasks.links.attachment,home_tasks.content,lesson_tasks.type,lesson_tasks.assessments,lesson_tasks.content",
                "_limit": "987654321"
            
            }
            urls.append(self.session.get(f"https://api.human.ua/v1/{self.human_id}/plan/theme/{url['theme']['id']}",
                                    
                                    cookies=self.cookies,
                                    params=params).json())

        with ThreadPoolExecutor(8) as get_task_executor:
            get_task_executor.map(get_task, self.get_tasks())
        
        

        with ThreadPoolExecutor(2) as check_executor:
            check_executor.map(get_links, urls)

        def tests():
            return [link for link in result if "naurok.com.ua/test" in link or "miyklas" in link or "vseosvi" in link or "wordwall" in link or "livework" in link]

        result.tests = tests

        return result
    
    def get_last_two_weeks_tasks_links(self) -> TaskLinks:
        """Получить все ссылки из всех заданных заданий, которые задали 2 недели назад и до текущего дня"""
        urls = []
        result = []
        def get_links(url) -> None:
            try:
                for task in url['lesson_tasks']:
                    if 'content' in task and 'blocks' in task['content']:
                        for block in task['content']['blocks']:
                            if 'link' in block['data']:
                                link = block['data']['link'].get('url')
                                if link:
                                    result.append(link)
            except:
                try:
                    for task in url['home_tasks']:
                        if 'content' in task and 'blocks' in task['content']:
                            for block in task['content']['blocks']:
                                if 'link' in block['data']:
                                    link = block['data']['link'].get('url')
                                    if link:
                                        result.append(link)
                except:
                    pass
        
        def get_task(url) -> None:
            if time.time() - 1209600 < int(url['published_at']):
                params = {
                    "expand": "members,home_tasks.assessments,home_tasks.recipients,home_tasks.type,home_tasks.home_tasks_users,home_tasks.files,home_tasks.links.attachment,home_tasks.content,lesson_tasks.type,lesson_tasks.assessments,lesson_tasks.content",
                    "_limit": "987654321"
                
                }
                urls.append(self.session.get(f"https://api.human.ua/v1/{self.human_id}/plan/theme/{url['theme']['id']}",
                                        cookies=self.cookies,
                                        params=params).json())

        with ThreadPoolExecutor(8) as get_task_executor:
            get_task_executor.map(get_task, self.get_tasks())
        
        
        
        with ThreadPoolExecutor(2) as check_executor:
            check_executor.map(get_links, urls)

        return TaskLinks(result)
    
    def get_analytics(self) -> dict[str: list[int]]:
        """Получить 'Пiдсумковi' оценки\n\n
        \nВозвращает словарь
        'Название урока': [оценка1, оценка2]"""
        result = {}
        response = self.session.get(f"https://api.human.ua/v1/{self.human_id}/analytics/common/student/1023544",
                                cookies=self.cookies,
                                ).json()
        
        for subject in response['thematicsAssessments']:
            print(subject['theme_container_title'])
            result[subject['subject_name']] = []

        for subject in response['thematicsAssessments']:
            result[subject['subject_name']].append(int(subject['int_value']))
        return result
    
    def get_tests_sort_by_subject(self, subject: str) -> TaskLinks:
        """Получает все тесты по указанному предмету.
        
        Аргументы:
            subject (str): Название предмета для фильтрации тестов
            
        Возвращает:
            TaskLinks: Объект с ссылками на тесты по указанному предмету"""
        result = []
        urls = []
        def get_links(url) -> None:
            try:
                for task in url['lesson_tasks']:
                    if 'content' in task and 'blocks' in task['content']:
                        for block in task['content']['blocks']:
                            if 'link' in block['data']:
                                link = block['data']['link'].get('url')
                                if link:
                                    result.append(link)
            except:
                try:
                    for task in url['home_tasks']:
                        if 'content' in task and 'blocks' in task['content']:
                            for block in task['content']['blocks']:
                                if 'link' in block['data']:
                                    link = block['data']['link'].get('url')
                                    if link:
                                        result.append(link)
                except:
                    pass
        def get_task(url) -> None:
            if subject in url['group']['subject']['i18n']['name']:
                params = {
                    "expand": "members,home_tasks.assessments,home_tasks.recipients,home_tasks.type,home_tasks.home_tasks_users,home_tasks.files,home_tasks.links.attachment,home_tasks.content,lesson_tasks.type,lesson_tasks.assessments,lesson_tasks.content",
                    "_limit": '987654321' #987654321
                
                }
                urls.append(self.session.get(f"https://api.human.ua/v1/{self.human_id}/plan/theme/{url['theme']['id']}",
                                        
                                        cookies=self.cookies,
                                        params=params).json())
        
        with ThreadPoolExecutor(8) as get_task_executor:
            get_task_executor.map(get_task, self.get_tasks())
        
        

        with ThreadPoolExecutor(2) as check_executor:
            check_executor.map(get_links, urls)

        return TaskLinks(result)
    
    def get_tasks_links_sort_by_date(self, date: int = 0) -> TaskLinks:
        """Получить все ссылки из заданий за выбранный период времени.

        Args:
            date (int): Период времени для поиска:
                0 = Текущая неделя
                1 = Прошлая неделя
                2 = Этот месяц
                3 = Прошлый месяц

        Returns:
            TaskLinks: Объект с найденными ссылками
        """
        def _get_time_bounds(date_option: int) -> tuple[int, int]:
            """Вычисляет временные границы для заданного периода"""
            now = datetime.now()
            
            if date_option == 0:  # Текущая неделя
                start = now - timedelta(days=now.weekday())
                end = start + timedelta(days=6)
            elif date_option == 1:  # Прошлая неделя
                start = now - timedelta(days=now.weekday() + 7)
                end = start + timedelta(days=6)
            elif date_option == 2:  # Текущий месяц
                start = datetime(now.year, now.month, 1)
                end = datetime(now.year, now.month, calendar.monthrange(now.year, now.month)[1])
            else:  # Прошлый месяц
                if now.month == 1:
                    year, month = now.year - 1, 12
                else:
                    year, month = now.year, now.month - 1
                start = datetime(year, month, 1)
                end = datetime(year, month, calendar.monthrange(year, month)[1])
            
            return (int(start.timestamp()), int(end.timestamp()))

        def _extract_links(task_data: dict) -> list[str]:
            """Извлекает ссылки из контента задания"""
            links = []
            for task_type in ['lesson_tasks', 'home_tasks']:
                if task_type in task_data:
                    for task in task_data[task_type]:
                        if 'content' in task and 'blocks' in task['content']:
                            for block in task['content']['blocks']:
                                if 'link' in block.get('data', {}):
                                    url = block['data']['link'].get('url')
                                    if url:
                                        links.append(url)
            return links

        def _process_task(task: dict) -> list[str]:
            """Обрабатывает задание и возвращает найденные ссылки"""
            start_time, end_time = time_bounds
            if not (start_time <= task.get('published_at', 0) <= end_time):
                return []

            try:
                response = self.session.get(
                    f"https://api.human.ua/v1/{self.human_id}/plan/theme/{task['theme']['id']}",
                    cookies=self.cookies,
                    params={
                        "expand": "members,home_tasks.content,lesson_tasks.content",
                        "_limit": "987654321"
                    },
                    timeout=10
                )
                response.raise_for_status()
                return _extract_links(response.json())
            except Exception as e:
                print(f"Error processing task {task.get('theme', {}).get('id')}: {e}")
                return []

        # Получаем временные границы
        time_bounds = _get_time_bounds(date)
        
        # Получаем все задания
        tasks = self.get_tasks()
        
        # Обрабатываем задания параллельно
        with ThreadPoolExecutor(max_workers=8) as executor:
            all_links = list(executor.map(_process_task, tasks))
        
        # Объединяем все найденные ссылки
        result = [link for sublist in all_links for link in sublist]
        
        return TaskLinks(result)
    
    def _get_my_courses(self) -> dict:
        """Получает список всех курсов, на которые записан пользователь, 
        включая информацию о участниках и количестве уроков"""
        params = {
            'expand': 'members,lesson_plans_count',
            '_limit': '987654321'
        }
        response = self.session.get(f'https://api.human.ua/v1/{self.human_id}/group/courses/my-courses',
                                cookies = self.cookies,
                                headers = self.headers,
                                params=params)
        return response.json()
    
    def get_my_classmates(self) -> dict:
        """Получить human_id всех однаклассников\n
        В формате:\n
        {\n
            human_id: "Фио"\n
        }"""
        members = self.session.get(f'https://api.human.ua/v1/{self.human_id}/group/group?expand=members.member',
                               cookies=self.cookies,
                               ).json()
        classmates = {}

        for member in members[0]['members']:
            if member['group_role_id'] > 4:
                classmates[member['user_id']] = (f"{member['member']['first_name']} {member['member']['last_name']} {member['member']['patronymic']}")
                
        return classmates
    
    def _get_analytics_by_human_id(self, human_id: str | int) -> dict[str: list[int]]:
        """Internal method to get analytics for a specific human ID"""
        result = {}
        response = self.session.get(f"https://api.human.ua/v1/{self.human_id}/analytics/common/student/{human_id}",
                                cookies=self.cookies,
                                ).json()
        
        for subject in response['thematicsAssessments']:
            result[subject['subject_name']] = []

        for subject in response['thematicsAssessments']:
            try:
                result[subject['subject_name']].append(int(subject['int_value']))
            except:
                result[subject['subject_name']].append(None)
        return result
    
    def get_analytics_classmates_id_marks(self) -> dict[int: list]:
        """Internal method to get analytics for all classmates"""
        result = {}
        classmates = self.get_my_classmates()
        def get_human_id_marks(id):
            try:
                marks = []
                response = self._get_analytics_by_human_id(id)
                if response:
                    for a in response:
                        for mark in response[a]:
                            if mark:
                                marks.append(mark) 
                if marks:
                    id = id, classmates[id]
                    if id == self.human_id:
                        id = 'You'
                    result[id] = marks
            except Exception as ex:
                print(ex)
                pass

        
        with ThreadPoolExecutor(len(classmates)/2) as executor:
            executor.map(get_human_id_marks, classmates)
        
        return result
    
    def get_leaderboard_my_classmates(self) -> dict:
        """Таблица лидеров одноклассников\n
        Возвращает словарь: \n
        {\n
            human_id: место_в_топе\n
        }"""
        analytics = self.get_analytics_classmates_id_marks()
        new_dict = {}
        for human_id, marks in analytics.items():
            if marks:
                new_dict[human_id] = round(sum(marks) / len(marks), 2)

        sorted_analytics = OrderedDict(
            sorted(new_dict.items(), key=lambda item: item[1], reverse=True)
        )

        result = {human_id[1]: rank for rank, human_id in enumerate(sorted_analytics, start=1)}

        result = OrderedDict(sorted(result.items(), key=lambda item: item[1]))

        return result

    def _get_group_id(self):
        """Internal method to get group ID"""
        response = self.session.get(f'https://api.human.ua/v1/{self.human_id}/group/group', 
                            cookies=self.cookies)
        return response.json()[0]['id']
    
    def _get_school_id(self, id: int = 0):
        params = {
            "expand": "members",
            "_limit": "987654321"
        }
        response = self.session.get(f"https://api.human.ua/v1/{self.human_id}/group/community-search",
                                cookies=self.cookies,
                                params=params)
        try:
            return response.json()[id]['id']
        except IndexError:
            raise ValueError('Not found')

    def get_members_of_school(self, id_school = 0):
        """Получить human_id всех учеников школы\n
        В формате:\n
        {\n
            human_id: "Фио"\n
        }"""
        params = {
            "expand": "members.member",
        }
        members = self.session.get(f"https://api.human.ua/v1/{self.human_id}/group/group/{self._get_school_id(id_school)}",
                                cookies=self.cookies,
                                params=params).json()
        members_school = {}

        for member in members['members']:
            if member['group_role_id'] == 5 and member['member']['status'] == 1:
                members_school[member['user_id']] = (f"{member['member']['first_name']} {member['member']['last_name']} {member['member']['patronymic']}")
                
        return members_school
    
    def get_analytics_school_id_marks(self):
        result = {}
        classmates = self.get_members_of_school()
        chunk_size = 50 
        
        def process_chunk(ids):
            chunk_results = {}
            for id in ids:
                try:
                    marks = self._get_analytics_by_human_id(id)
                    if marks:
                        chunk_results[(id, classmates[id])] = [
                            m for subj in marks.values() 
                            for m in subj if m is not None
                        ]
                except Exception as ex:
                    print(f"Error processing {id}: {ex}")
            return chunk_results

        chunks = [list(classmates.keys())[i:i + chunk_size] 
                for i in range(0, len(classmates), chunk_size)]
        
        with ThreadPoolExecutor(max_workers=min(32, len(chunks))) as executor:
            chunk_results = executor.map(process_chunk, chunks)
            
        for chunk_result in chunk_results:
            result.update(chunk_result)
        
        return result
    def get_leaderboard_of_my_school(self):
        """Таблица лидеров школы\n
        Возвращает словарь: \n
        {\n
            human_id: место_в_топе\n
        }"""
        analytics = self.get_analytics_school_id_marks()
        
        sorted_analytics = sorted(
            ((name, sum(marks)/len(marks)) 
            for (_, name), marks in analytics.items() if marks),
            key=lambda x: x[1],
            reverse=True
        )
        
        # Создаем результат за один проход
        return OrderedDict(
            (name, i) for i, (name, _) 
            in enumerate(sorted_analytics, 1)
        )