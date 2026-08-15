from splent_io.splent_feature_careers.models import CareersApplication
from splent_framework.seeders.BaseSeeder import BaseSeeder


class SplentFeatureCareersSeeder(BaseSeeder):
    def run(self):
        self.seed(
            [
                CareersApplication(
                    first_name="Laura",
                    last_name="Jiménez",
                    email="laura.jimenez@example.com",
                    university="Universidad de Sevilla",
                    degree="Ingeniería Informática",
                    talent_pool=True,
                ),
                CareersApplication(
                    first_name="Carlos",
                    last_name="Ortega",
                    email="carlos.ortega@example.com",
                    university="Universidad de Málaga",
                    degree="Ingeniería del Software",
                    talent_pool=False,
                    read=True,
                ),
            ]
        )
